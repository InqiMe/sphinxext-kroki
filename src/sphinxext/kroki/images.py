"""In the write phase, each ``diagram`` node becomes what the current builder can show."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from docutils import nodes
from sphinx.errors import ConfigError

from sphinxext.kroki.directive import diagram
from sphinxext.kroki.drawing import draw_missing, failure, picture_file, picture_formats
from sphinxext.kroki.formats import KROKI_FORMATS, MIME_TYPES
from sphinxext.kroki.picture import picture, picture_source

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config

_FALLBACK_FORMATS = ("png", "jpeg")


def check_settings(app: Sphinx, config: Config) -> None:
    """Refuse a ``kroki_url`` or ``kroki_html_fallback_formats`` that cannot work.

    An empty ``kroki_url``, which is what ``-D kroki_url=`` gives, becomes ``None``. Either value
    means that the build asks no server.

    Sphinx calls this at ``config-inited``.

    Args:
        app: The Sphinx application.
        config: The project's configuration.

    Raises:
        ConfigError: For an address without an ``http`` or ``https`` scheme and a host, or for a
            fallback entry with an unknown diagram type, a format other than ``png`` or ``jpeg``,
            or a format Kroki does not offer for that type. SVG is never a fallback, because it is
            always the primary format in HTML builders.
    """
    if config.kroki_url == "":
        config.kroki_url = None
    if config.kroki_url is not None:
        address = urlsplit(config.kroki_url)
        if address.scheme not in ("http", "https") or not address.netloc:
            message = (
                "kroki_url must be an http or https address with a host, or None "
                f"(-D kroki_url= on the command line), not {config.kroki_url!r}."
            )
            raise ConfigError(message)
    for diagram_type, output_format in config.kroki_html_fallback_formats.items():
        if diagram_type not in KROKI_FORMATS:
            message = (
                f"kroki_html_fallback_formats names an unknown diagram type, {diagram_type!r}."
            )
            raise ConfigError(message)
        if output_format not in _FALLBACK_FORMATS:
            message = (
                f"kroki_html_fallback_formats: the fallback for {diagram_type} "
                f"must be png or jpeg, not {output_format!r}."
            )
            raise ConfigError(message)
        offered = KROKI_FORMATS[diagram_type]
        if output_format not in offered:
            message = (
                f"kroki_html_fallback_formats: Kroki renders {diagram_type} only as "
                f"{', '.join(offered)}, not as {output_format}."
            )
            raise ConfigError(message)


def place_diagrams(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    """Replace each ``diagram`` node with what the current builder can show.

    Sphinx calls this at ``doctree-resolved``. A builder that accepts no image types gets the
    diagram source as a literal block, and Kroki is not called. Any other builder gets an ``image``
    node in the first format it accepts that Kroki offers. docutils' ``replace_self()`` moves the
    node's ``ids`` and ``names`` to the replacement, so a label before the diagram keeps its anchor.

    In an HTML builder, a diagram whose type is listed in ``kroki_html_fallback_formats`` becomes
    a ``picture`` node. Its ``picture_source`` holds the primary format for browsers, and its
    ``image`` holds the fallback for converters that read HTML, such as pandoc.

    The pictures of a whole document are drawn together. Those of a site's pages are mostly in the
    cache already, from :func:`~sphinxext.kroki.drawing.draw_before_writing`.

    Args:
        app: The Sphinx application.
        doctree: The resolved doctree of a page, or of an assembled document.
        docname: The page, or the root page of an assembled document.

    Raises:
        DiagramError: For a diagram that the builder can't show, or for render failures. Its message
            names the page and line of each diagram.
    """
    diagrams = list(doctree.findall(diagram))
    if not app.builder.supported_image_types:
        for node in diagrams:
            node.replace_self(_source_block(node))
        return
    for node in diagrams:
        _check_formats(app, node)
    draw_missing(app, diagrams)
    for node in diagrams:
        node.replace_self(_drawn(app, node, docname))


def _source_block(node: diagram) -> nodes.literal_block:
    block = nodes.literal_block(node["diagram_source"], node["diagram_source"])
    block["language"] = node["diagram_type"]
    return block


def _check_formats(app: Sphinx, node: diagram) -> None:
    if picture_formats(app, node):
        return
    accepted = ", ".join(app.builder.supported_image_types)
    offered = ", ".join(KROKI_FORMATS[node["diagram_type"]])
    raise failure(
        app,
        node,
        f"The {app.builder.name} builder accepts {accepted}, "
        f"but Kroki renders {node['diagram_type']} only as {offered}.",
    )


def _drawn(app: Sphinx, node: diagram, docname: str) -> nodes.Element:
    formats = picture_formats(app, node)
    paths = [str(picture_file(app, node, output_format)) for output_format in formats]
    for path in paths:
        app.env.images.add_file(docname, path)
    if len(formats) == 1:
        return _image(node, formats[0], paths[0])
    mime_type = MIME_TYPES[formats[0]]
    source = picture_source(uri=paths[0], candidates={mime_type: paths[0]}, mime_type=mime_type)
    fallback_image = _image(node, formats[1], paths[1])
    fallback_image["classes"].append("no-scaled-link")
    return picture("", source, fallback_image)


def _image(node: diagram, output_format: str, path: str) -> nodes.image:
    image = nodes.image(uri=path, candidates={MIME_TYPES[output_format]: path}, alt=node["alt"])
    for name in ("width", "height", "align"):
        if name in node:
            image[name] = node[name]
    image["classes"].extend(node["image_classes"])
    return image
