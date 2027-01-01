"""These tests check how a build asks the server for the pictures that the cache lacks.

They cover how many it asks for at once, what it sends, when it stops asking, and which diagrams it
names when something goes wrong.
"""

from __future__ import annotations

import re
import shutil
import signal
import subprocess
import sys
import time
from textwrap import indent

import pytest
from conftest import CUT_OFF, FILES, REST_CONF, Answer, write_project

from sphinxext.kroki.errors import DiagramError
from sphinxext.kroki.render import render

SLOW_SVG = Answer(200, *FILES["svg"], delay=0.2, together=4)
SLOW_PNG = Answer(200, *FILES["png"], delay=0.2, together=4)
"""The server answers these when four are open together. The delay lets it see a fifth, too."""


def kroki_directive(source: str, diagram_type: str = "mermaid") -> str:
    return f".. kroki:: {diagram_type}\n   :alt: A diagram.\n\n   {source}\n\n"


def site(*pages: str) -> dict[str, str]:
    """Return the files of a site with a start page and these pages, named p01, p02 and so on.

    Each page starts with a title of two lines and a blank line, so its text starts at line 4.
    """
    files = {f"p{number:02}.rst": f"Page\n====\n\n{text}" for number, text in enumerate(pages, 1)}
    listed = "".join(f"   {name.removesuffix('.rst')}\n" for name in files)
    return {"index.rst": f"Index\n=====\n\n.. toctree::\n\n{listed}", **files}


TWELVE_DIAGRAMS = site(
    *(
        kroki_directive(f"graph TD; A-->B{page}") + kroki_directive(f"graph TD; A-->C{page}")
        for page in range(6)
    )
)


@pytest.mark.parametrize("builder", ["html", "epub", "singlehtml", "latex"])
def test_pictures_are_drawn_four_at_once(build, kroki, tmp_path, builder):
    kroki.answer("/mermaid/svg", SLOW_SVG)
    kroki.answer("/mermaid/png", SLOW_PNG)

    app = build(write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS), builder)

    assert (len(kroki.requests), kroki.most_at_once) == (12, 4)
    assert "drawing diagrams... " in app.status.getvalue()


def test_an_unchanged_page_that_is_written_again_is_drawn_ahead_too(build, kroki, tmp_path):
    kroki.answer("/mermaid/svg", SLOW_SVG)
    app = build(write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS))
    shutil.rmtree(app.doctreedir / "kroki")
    kroki.requests.clear()
    kroki.most_at_once = 0

    app.build(force_all=True)

    assert (len(kroki.requests), kroki.most_at_once) == (12, 4)


def below(directive: str, content: str) -> str:
    return f".. {directive}\n\n{indent(content, '   ')}"


# Each diagram's source says where the diagram stands.
GUIDE = "".join(
    [
        kroki_directive("for everybody"),
        # The diagram isn't the direct child of the only node.
        below("only:: internal", below("note::", kroki_directive("internal"))),
        below("ifconfig:: False", kroki_directive("below a false ifconfig")),
        below("ifconfig:: True", kroki_directive("below a true ifconfig")),
        below("only:: html", kroki_directive("only in HTML", "excalidraw")),
        # Sphinx warns about this expression and keeps the content.
        below("only:: html and", kroki_directive("below a wrong expression")),
    ]
)
SENT = {
    "html": [
        "below a true ifconfig",
        "below a wrong expression",
        "for everybody",
        "only in HTML",
        "outside the toctree",
    ],
    "singlehtml": [
        "below a true ifconfig",
        "below a wrong expression",
        "for everybody",
        "only in HTML",
    ],
    "latex": ["below a true ifconfig", "below a wrong expression", "for everybody"],
}


@pytest.mark.parametrize(("builder", "sent"), SENT.items(), ids=SENT.keys())
def test_only_what_readers_get_is_sent(build, kroki, tmp_path, builder, sent):
    # A diagram that readers don't get may be a secret, and the server may be a public one.
    conf = REST_CONF.replace('["', '["sphinx.ext.ifconfig", "')
    outside = ":orphan:\n\nOutside\n=======\n\n" + kroki_directive("outside the toctree")
    pages = {**site(GUIDE), "outside.rst": outside}

    app = build(write_project(tmp_path / "src", conf, pages), builder)

    assert sorted(request.body.decode() for request in kroki.requests) == sent
    assert app.warning.getvalue().count("exception while evaluating only") == 1


def test_both_formats_are_drawn_ahead(build, kroki, tmp_path):
    # Only the PNG files are slow, and each page has one. Four of them are open together only if
    # they are drawn before the pages.
    kroki.answer("/mermaid/png", SLOW_PNG)
    pages = site(*(kroki_directive(f"graph TD; A-->B{page}") for page in range(4)))
    srcdir = write_project(tmp_path / "src", REST_CONF, pages)

    build(srcdir, kroki_html_fallback_formats={"mermaid": "png"})

    assert (len(kroki.requests), kroki.most_at_once) == (8, 4)


def test_each_refused_diagram_is_named(make_app, kroki, tmp_path):
    kroki.answer("/plantuml/svg", Answer(400, "text/plain", b"Error 400: no PlantUML"))
    # A 500 may be the fault of this one diagram, so it gets a second try and ends nothing.
    kroki.answer("/d2/svg", Answer(500, "text/plain", b"Error 500: no D2"))
    pages = site(
        kroki_directive("the same", "plantuml"),
        kroki_directive("good") + kroki_directive("another", "d2"),
        kroki_directive("the same", "plantuml"),
    )
    app = make_app(write_project(tmp_path / "src", REST_CONF, pages))

    with pytest.raises(DiagramError) as caught:
        app.build()

    refused = f"Kroki at {kroki.url} could not render the"
    failures = [
        ("p01.rst:4:", f"{refused} plantuml diagram as svg: HTTP 400:\nno PlantUML"),
        ("p02.rst:9:", f"{refused} d2 diagram as svg: HTTP 500:\nno D2"),
        ("p03.rst:4:", f"{refused} plantuml diagram as svg: HTTP 400:\nno PlantUML"),
    ]
    assert str(caught.value) == "\n".join(f"{place} {text}" for place, text in failures)
    logged = "".join(f"{place} ERROR: {text}\n" for place, text in failures)
    assert logged in re.sub(r"\x1b\[[\d;]*m", "", app.warning.getvalue())  # Sphinx logs in colour.
    paths = [request.path for request in kroki.requests]
    assert (paths.count("/plantuml/svg"), paths.count("/d2/svg")) == (1, 2)


FALLBACK = {"kroki_html_fallback_formats": {"mermaid": "png"}}
ONE_MISTAKE = {
    "SVG and PNG": ("html", FALLBACK, site(kroki_directive("refused")), "p01.rst:4: ", 2),
    # The htmlhelp builder is an HTML builder without SVG, so PNG is its first format too.
    "PNG and PNG": ("htmlhelp", FALLBACK, site(kroki_directive("refused")), "p01.rst:4: ", 1),
    "a file included in two pages": (
        "html",
        {},
        {
            **site(".. include:: shared.inc\n", ".. include:: shared.inc\n"),
            "shared.inc": kroki_directive("refused"),
        },
        "shared.inc:1: ",
        1,
    ),
}


@pytest.mark.parametrize(
    ("builder", "settings", "files", "place", "requests"),
    ONE_MISTAKE.values(),
    ids=ONE_MISTAKE.keys(),
)
def test_one_mistake_is_named_once(
    make_app, kroki, tmp_path, builder, settings, files, place, requests
):
    for output_format in ("svg", "png"):
        kroki.answer(f"/mermaid/{output_format}", Answer(400, "text/plain", b"Error 400: no"))
    app = make_app(write_project(tmp_path / "src", REST_CONF, files), builder, **settings)

    with pytest.raises(DiagramError) as caught:
        app.build()

    assert str(caught.value).startswith(place)
    assert str(caught.value).count("could not render") == 1
    assert app.warning.getvalue().count("could not render") == 1
    assert len(kroki.requests) == requests


OFFLINE_PAGES = site(
    kroki_directive("graph TD; A-->B"),
    kroki_directive("graph TD; kept") + kroki_directive("graph TD; C-->D"),
    kroki_directive("graph TD; E-->F"),
)
# Each row has the builder, the settings, the format of the one kept picture, and the place and
# format of each missing one.
OFFLINE = {
    "html": (
        "html",
        {"kroki_url": None},
        "svg",
        [("p01.rst:4", "svg"), ("p02.rst:9", "svg"), ("p03.rst:4", "svg")],
    ),
    # The empty string is what -D kroki_url= gives.
    "latex, with a directory of its own": (
        "latex",
        {"kroki_url": "", "kroki_cache_dir": "diagrams"},
        "png",
        [("p01.rst:4", "png"), ("p02.rst:9", "png"), ("p03.rst:4", "png")],
    ),
    "html with a PNG fallback": (
        "html",
        {"kroki_url": None, "kroki_cache_dir": "diagrams", **FALLBACK},
        "svg",
        [("p01.rst:4", "svg"), ("p02.rst:4", "png"), ("p02.rst:9", "svg"), ("p03.rst:4", "svg")],
    ),
}


@pytest.mark.parametrize(
    ("builder", "settings", "kept", "missing"), OFFLINE.values(), ids=OFFLINE.keys()
)
def test_an_offline_build_names_each_missing_picture(
    make_app, kroki, tmp_path, builder, settings, kept, missing
):
    srcdir = write_project(tmp_path / "src", REST_CONF, OFFLINE_PAGES)
    app = make_app(srcdir, builder, **settings)
    written = settings.get("kroki_cache_dir")
    cache = app.doctreedir / "kroki" if written is None else srcdir / written
    render("mermaid", kept, "graph TD; kept", server=kroki.url, cache_dir=cache, timeout=5)
    kroki.requests.clear()

    with pytest.raises(DiagramError) as caught:
        app.build()

    directory = cache if written is None else written
    failures = [
        (
            f"{place}:",
            f"The {output_format} picture of this mermaid diagram isn't in {directory}, "
            "and kroki_url = None keeps the build offline.",
        )
        for place, output_format in missing
    ]
    last_line = (
        "Build once with the address of your Kroki server, for example with "
        "-D kroki_url=<address>, and keep the pictures."
    )
    lines = [f"{place} {text}" for place, text in failures]
    assert str(caught.value) == "\n".join([*lines, last_line])
    logged = "".join(f"{place} ERROR: {text}\n" for place, text in failures)
    assert logged in re.sub(r"\x1b\[[\d;]*m", "", app.warning.getvalue())  # Sphinx logs in colour.
    assert kroki.requests == []
    assert "drawing diagrams... " not in app.status.getvalue()


def test_the_error_that_ends_the_drawing_is_named_last(build, kroki, tmp_path):
    # The other picture has to start before the server counts as unavailable.
    kroki.answer("/mermaid/svg", Answer(503, "text/plain", b"Error 503: busy", together=2))
    kroki.answer("/plantuml/svg", Answer(400, "text/plain", b"Error 400: no PlantUML"))
    pages = site(kroki_directive("busy"), kroki_directive("refused", "plantuml"))

    with pytest.raises(DiagramError) as caught:
        build(write_project(tmp_path / "src", REST_CONF, pages))

    refused = f"Kroki at {kroki.url} could not render the"
    assert str(caught.value) == (
        f"p02.rst:4: {refused} plantuml diagram as svg: HTTP 400:\nno PlantUML\n"
        f"p01.rst:4: {refused} mermaid diagram as svg: HTTP 503:\nbusy"
    )


# Four pictures are asked for at once, each at most twice. No other picture follows them.
ENDS = {
    "cut-off body": (CUT_OFF, {}, 8),
    # A proxy sends 502 and 504 when the server behind it is down.
    "502": (Answer(502, "text/html", b"Bad Gateway"), {}, 8),
    "503": (Answer(503, "text/plain", b"Error 503: busy"), {}, 8),
    "504": (Answer(504, "text/html", b"Gateway Timeout"), {}, 8),
    "429 with a long wait": (
        Answer(429, "text/plain", b"Error 429: slow down", headers={"Retry-After": "120"}),
        {},
        4,
    ),
    "a cache below a file": (Answer(200, *FILES["svg"]), {"kroki_cache_dir": "conf.py/kroki"}, 4),
}


@pytest.mark.parametrize(("answer", "settings", "most_requests"), ENDS.values(), ids=ENDS.keys())
def test_nobody_waits_for_a_server_that_is_unavailable(
    build, kroki, tmp_path, answer, settings, most_requests
):
    kroki.answer("/mermaid/svg", answer)

    with pytest.raises(DiagramError) as caught:
        build(write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS), **settings)

    assert str(caught.value).startswith("p01.rst:4: ")
    assert str(caught.value).count("diagram as svg") == 1
    assert len(kroki.requests) <= most_requests


def test_an_unforeseen_error_reaches_the_user(build, tmp_path):
    # The build must not wait for a thread that such an error has ended.
    srcdir = write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS)

    with pytest.raises(ValueError, match="null"):
        build(srcdir, kroki_cache_dir="nul\0byte")


def test_an_unchanged_project_asks_for_nothing(build, kroki, tmp_path):
    srcdir = write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS)
    app = build(srcdir)
    shutil.rmtree(app.doctreedir / "kroki")
    kroki.requests.clear()

    build(srcdir)

    assert kroki.requests == []


def sphinx_build(kroki, srcdir, outdir, *flags: str) -> list[str]:
    """Return the command of a build in a process of its own."""
    command = [sys.executable, "-m", "sphinx", *flags, "-b", "html"]
    return [*command, "-D", f"kroki_url={kroki.url}", str(srcdir), str(outdir)]


def test_a_parallel_build_has_every_picture(kroki, tmp_path):
    kroki.answer("/mermaid/svg", SLOW_SVG)
    pages = site(*(kroki_directive(f"graph TD; A-->B{page}") for page in range(12)))
    srcdir = write_project(tmp_path / "src", REST_CONF, pages)
    outdir = tmp_path / "out"

    command = sphinx_build(kroki, srcdir, outdir, "-j", "2")
    result = subprocess.run(command, capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert len(list((outdir / "_images").iterdir())) == 12
    assert (len(kroki.requests), kroki.most_at_once) == (12, 4)


def test_ctrl_c_ends_the_build_at_once(kroki, tmp_path):
    kroki.answer("/mermaid/svg", Answer(200, *FILES["svg"], delay=20))
    srcdir = write_project(tmp_path / "src", REST_CONF, TWELVE_DIAGRAMS)
    process = subprocess.Popen(
        sphinx_build(kroki, srcdir, tmp_path / "out"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        while not kroki.requests:
            assert process.poll() is None
            time.sleep(0.01)
        process.send_signal(signal.SIGINT)
        process.wait(timeout=5)
    finally:
        process.kill()
        process.wait()

    assert len(kroki.requests) <= 4
