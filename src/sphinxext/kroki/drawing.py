"""Ask the server for the pictures that the cache lacks, several at once.

The pictures of a site are drawn right before Sphinx writes its pages. If all pages go into one file,
such as a PDF, they are drawn when Sphinx has put it together. A picture is never asked for earlier
than that, since the server may be a public one, and a diagram that readers don't get may be a
secret. When ``kroki_url`` is ``None``, no server is asked, and each missing picture is named at
the moment when it would be drawn.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterable, Iterator, Set
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from sphinx import addnodes
from sphinx.builders.html import StandaloneHTMLBuilder
from sphinx.builders.singlehtml import SingleFileHTMLBuilder
from sphinx.util.display import status_iterator

from sphinxext.kroki.directive import diagram
from sphinxext.kroki.errors import DiagramError, diagram_error
from sphinxext.kroki.formats import primary_format
from sphinxext.kroki.render import (
    _NO_SERVER,
    CacheWriteError,
    RenderError,
    _ServerUnavailableError,
    cache_file,
    render,
)

if TYPE_CHECKING:
    from sphinx.application import Sphinx

TIMEOUT = 30.0
"""The extension waits this many seconds for the connection to Kroki and for each read.

It is the same as the default of Sphinx's own ``linkcheck_timeout``, which is 30 seconds in
Sphinx 9.2.
"""

PICTURES_AT_ONCE = 4
"""The build asks the server for at most this many pictures at the same time."""

_HOW_TO_DRAW = (
    "Build once with the address of your Kroki server, for example with -D kroki_url=<address>, "
    "and keep the pictures."
)


class _Picture(NamedTuple):
    """One picture that a diagram needs, and its file in the cache.

    Equal diagrams share the file, so ``path`` tells different requests apart.
    """

    node: diagram
    output_format: str
    path: Path


def draw_before_writing(app: Sphinx) -> None:
    """Have the pictures of a site drawn right before Sphinx writes its pages.

    Sphinx calls this at ``builder-inited``. A builder that puts all pages into one file gets no
    such step, because it is told about pages that don't get into the file. Its pictures are drawn
    when :func:`~sphinxext.kroki.images.place_diagrams` gets the whole document.

    Args:
        app: The Sphinx application.
    """
    builder = app.builder
    if not isinstance(builder, StandaloneHTMLBuilder) or isinstance(builder, SingleFileHTMLBuilder):
        return
    prepare_writing = builder.prepare_writing

    def draw_and_prepare_writing(docnames: Set[str]) -> None:
        # As a generator, this keeps only the pages in memory that lack a picture.
        diagrams = (
            node
            for docname in sorted(docnames)
            for node in app.env.get_doctree(docname).findall(diagram)
            if _is_sure_to_be_shown(app, node)
        )
        draw_missing(app, diagrams)
        prepare_writing(docnames)

    # Sphinx has no event that names the pages it is about to write. It passes them to this method,
    # once and before it starts the processes that write the pages.
    builder.prepare_writing = draw_and_prepare_writing


def _is_sure_to_be_shown(app: Sphinx, node: diagram) -> bool:
    """Tell whether a page still holds this diagram when Sphinx writes it.

    Before the writing, a page also holds what readers never get. Any other diagram is drawn with
    its page, when Sphinx and the extensions have taken that out. This can't see an extension that
    takes an ordinary docutils node out of a page later.
    """
    ancestor = node.parent
    while ancestor is not None:
        # A node of an extension, such as that of ifconfig or todo, may take its content with it.
        if type(ancestor).__module__ not in ("docutils.nodes", "sphinx.addnodes"):
            return False
        if isinstance(ancestor, addnodes.only):
            try:
                if not app.tags.eval_condition(ancestor["expr"]):
                    return False
            # Sphinx warns about a wrong expression when it writes the page, and keeps the content.
            except Exception:
                return False
        ancestor = ancestor.parent
    return True


def picture_formats(app: Sphinx, node: diagram) -> list[str]:
    """Return the output formats that the current builder needs for a diagram.

    Args:
        app: The Sphinx application.
        node: The diagram.

    Returns:
        The first format that the builder accepts and Kroki offers. In an HTML builder, the format
        from ``kroki_html_fallback_formats`` follows it. The list is empty if the builder accepts
        none that Kroki offers.
    """
    diagram_type = node["diagram_type"]
    output_format = primary_format(diagram_type, app.builder.supported_image_types)
    if output_format is None:
        return []
    if app.builder.format == "html":
        fallback = app.config.kroki_html_fallback_formats.get(diagram_type)
        if fallback is not None:
            return [output_format, fallback]
    return [output_format]


def picture_file(app: Sphinx, node: diagram, output_format: str) -> Path:
    """Return the path of a diagram's picture in the cache, whether or not it is there."""
    return cache_file(
        node["diagram_type"],
        output_format,
        node["diagram_source"],
        cache_dir=cache_dir(app),
    )


def cache_dir(app: Sphinx) -> Path:
    """Return the cache directory.

    A relative ``kroki_cache_dir`` starts at the configuration directory. When the setting is
    ``None``, the cache is the ``kroki`` directory inside the doctree directory.
    """
    if app.config.kroki_cache_dir is None:
        return Path(app.doctreedir) / "kroki"
    return Path(app.confdir) / app.config.kroki_cache_dir


def draw_missing(app: Sphinx, nodes: Iterable[diagram]) -> None:
    """Draw the pictures of these diagrams that the cache lacks, each different one once.

    Args:
        app: The Sphinx application.
        nodes: The diagrams, in the order in which failures are to be reported.

    Raises:
        DiagramError: If any picture can't be drawn. Its message names the page and line of every
            diagram that the server refused. If errors ended the drawing, the first of them in the
            order of the diagrams follows. When ``kroki_url`` is ``None``, it names every diagram
            that lacks a picture, and its last line says how to draw them.
    """
    missing = []
    for node in nodes:
        for output_format in picture_formats(app, node):
            path = picture_file(app, node, output_format)
            if not path.is_file():
                missing.append(_Picture(node, output_format, path))
    if not missing:
        return
    offline = app.config.kroki_url is None
    if offline:
        errors = {picture.path: RenderError(_NO_SERVER) for picture in missing}
    else:
        errors = _draw(app, list({picture.path: picture for picture in missing}.values()))
    failed = [(picture, errors[picture.path]) for picture in missing if picture.path in errors]
    if not failed:
        return
    refused, ending = {}, []
    for picture, error in failed:
        if _ends_the_drawing(error):
            ending.append((picture, error))
            continue
        # One mistake can fail twice: as SVG and as the fallback, or in a file that two pages
        # include. The source keeps two diagrams apart for which docutils recorded no line.
        node = picture.node
        mistake = (node.source, node.line, node["diagram_type"], node["diagram_source"])
        refused.setdefault(mistake, (picture, error))
    reported = [*refused.values(), *ending[:1]]
    messages = [str(_render_failure(app, picture, error)) for picture, error in reported]
    if offline:
        messages.append(_HOW_TO_DRAW)
    raise DiagramError("\n".join(messages)) from reported[0][1]


def _draw(app: Sphinx, pictures: list[_Picture]) -> dict[Path, RenderError]:
    """Draw these pictures, and return the error of each that failed by its path.

    After an error that ends the drawing, the remaining pictures are neither drawn nor returned.
    """
    server, directory = app.config.kroki_url, cache_dir(app)
    waiting: queue.SimpleQueue[_Picture] = queue.SimpleQueue()
    for picture in pictures:
        waiting.put(picture)
    results: queue.SimpleQueue[tuple[_Picture, Exception | None] | None] = queue.SimpleQueue()
    stop = threading.Event()

    def draw_pictures() -> None:
        while not stop.is_set():
            try:
                picture = waiting.get_nowait()
            except queue.Empty:
                break
            error = None
            try:
                render(
                    picture.node["diagram_type"],
                    picture.output_format,
                    picture.node["diagram_source"],
                    server=server,
                    cache_dir=directory,
                    timeout=TIMEOUT,
                )
            # The main thread waits for a result, so it has to get any error there is.
            except Exception as caught:
                error = caught
                if _ends_the_drawing(error):
                    stop.set()
            results.put((picture, error))
        results.put(None)

    # This is no ThreadPoolExecutor, because Python waits for the threads of one after Ctrl+C. With
    # a server that hangs, the build would then go on until each of them has tried twice.
    threads = [
        threading.Thread(target=draw_pictures, daemon=True)
        for _ in range(min(PICTURES_AT_ONCE, len(pictures)))
    ]
    for thread in threads:
        thread.start()

    def finished() -> Iterator[tuple[_Picture, Exception | None]]:
        for _ in threads:
            # Each thread puts None after its last picture.
            yield from iter(results.get, None)

    errors = {}
    try:
        for picture, error in status_iterator(
            finished(),
            "drawing diagrams... ",
            "darkgreen",
            len(pictures),
            app.verbosity,
            stringify_func=lambda result: result[0].node["diagram_type"],
        ):
            if isinstance(error, RenderError):
                errors[picture.path] = error
            elif error is not None:
                raise error
    finally:
        # After Ctrl+C, no thread starts another picture.
        stop.set()
    # Sphinx forks for a parallel build next, and a process must not fork while it has threads.
    for thread in threads:
        thread.join()
    return errors


def _ends_the_drawing(error: Exception) -> bool:
    """Tell whether the other pictures would fail for the same reason."""
    return isinstance(error, (_ServerUnavailableError, CacheWriteError))


def _render_failure(app: Sphinx, picture: _Picture, error: RenderError) -> DiagramError:
    diagram_type = picture.node["diagram_type"]
    if app.config.kroki_url is None:
        # The message names the directory as conf.py writes it.
        directory = app.config.kroki_cache_dir
        if directory is None:
            directory = cache_dir(app)
        text = (
            f"The {picture.output_format} picture of this {diagram_type} diagram isn't in "
            f"{directory}, and kroki_url = None keeps the build offline."
        )
        return failure(app, picture.node, text)
    what = f"the {diagram_type} diagram as {picture.output_format}"
    if isinstance(error, CacheWriteError):
        return failure(app, picture.node, f"Cannot render {what}: {error}")
    text = f"Kroki at {app.config.kroki_url} could not render {what}: {error}"
    return failure(app, picture.node, text)


def failure(app: Sphinx, node: diagram, text: str) -> DiagramError:
    """Log what is wrong with a diagram, and return the error, which names its page and line."""
    return diagram_error(Path(app.srcdir), node.source, node.line, text)
