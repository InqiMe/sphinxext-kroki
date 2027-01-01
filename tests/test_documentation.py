"""The documentation's examples build and run, its images belong to their sources, and its claims hold.

The documentation is the README and the pages in ``docs/``. The tests read them together, so a table
or a checked sentence may stand on any page, but only on one.
"""

from __future__ import annotations

import ast
import hashlib
import re
import shutil
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from conftest import FENCE, KEY, PICTURE, REST_CONF, Answer, write_project
from sphinx.errors import ConfigError
from sphinx.testing.util import SphinxTestApp

# The package has no public API beyond render(). The documented tables and numbers are checked
# against the code's own format table, selection function and constants. A fixture sets RETRY_WAIT to
# 0 for each test, but this name keeps the real value.
from sphinxext.kroki.drawing import PICTURES_AT_ONCE, TIMEOUT
from sphinxext.kroki.errors import DiagramError
from sphinxext.kroki.formats import KROKI_FORMATS, primary_format
from sphinxext.kroki.render import RETRY_WAIT

ROOT = Path(__file__).parents[1]
DOCS = sorted(f"docs/{path.name}" for path in (ROOT / "docs").glob("*.md"))
PAGES = {name: (ROOT / name).read_text(encoding="utf-8") for name in ["README.md", *DOCS]}
README = PAGES["README.md"]
DOCUMENTATION = "\n".join(PAGES.values())
PROSE = " ".join(DOCUMENTATION.split())
"""This is the documentation with each run of whitespace made one space.

That way a sentence matches even where a page breaks it across lines.
"""
REPOSITORY = "https://github.com/InqiMe/sphinxext-kroki/blob/main/"
# The images are linked on main, and PyPI keeps the README of a release, with these links, for
# good. So an image file that a release has shown stays in images/, also after its example changes
# and gets a new file.
RAW = "https://raw.githubusercontent.com/InqiMe/sphinxext-kroki/main/"
"""PyPI shows the README too, so it links to the repository's files by these absolute prefixes."""
FORMATS = ("svg", "png", "pdf", "jpeg")


def code_blocks(info: str) -> list[str]:
    """Return the body of each documented code block whose info string is ``info``."""
    return re.findall(rf"^```{re.escape(info)}\n(.*?)^```$", DOCUMENTATION, re.M | re.S)


PYTHON = code_blocks("python")
CONF = "".join(
    [
        'project = "documentation"\n',
        *(b for b in PYTHON if not b.startswith("from ")),
        'extensions.append("myst_parser")\n',
    ]
)
"""This conf.py holds every line that the documentation tells a user to put there.

The README asks for myst_parser in a sentence, because only pages in Markdown need it.
"""
[RENDER_EXAMPLE] = [b for b in PYTHON if b.startswith("from ")]

# The MyST examples sit inside four-backtick blocks, so that the pages show their fences.
MYST_DIAGRAMS = re.findall(r"^```\{kroki\}.*?^```$", DOCUMENTATION, re.M | re.S)
REST_DIAGRAMS = code_blocks("rst")
EXAMPLES = {
    "myst": ("index.md", "# Examples\n\n", MYST_DIAGRAMS),
    "rest": ("index.rst", "Examples\n========\n\n", REST_DIAGRAMS),
}


@pytest.mark.parametrize(("page_name", "title", "diagrams"), EXAMPLES.values(), ids=EXAMPLES.keys())
def test_the_documented_examples_build(build, tmp_path, page_name, title, diagrams):
    assert diagrams
    page = title + "\n\n".join(diagrams) + "\n"
    app = build(write_project(tmp_path / "src", CONF, {page_name: page}))

    html = (app.outdir / "index.html").read_text(encoding="utf-8")
    assert len(re.findall(rf'src="_images/{KEY}\.\w+"', html)) == len(diagrams)
    # The documented conf.py lines give Mermaid a PNG fallback, so each Mermaid diagram is a <picture>.
    mermaid = [d for d in diagrams if re.match(r"(```\{kroki\}|\.\. kroki::) mermaid\n", d)]
    assert len(PICTURE.findall(html)) == len(mermaid)


def test_the_documented_render_example_runs(kroki, tmp_path, monkeypatch, capsys):
    # The example names kroki.io. Here it calls the fake server, and its cache lands in tmp_path.
    assert RENDER_EXAMPLE.count('"https://kroki.io"') == 1
    monkeypatch.chdir(tmp_path)

    exec(RENDER_EXAMPLE.replace('"https://kroki.io"', repr(kroki.url)), {})

    [printed] = capsys.readouterr().out.splitlines()
    assert (tmp_path / printed).is_file()
    assert [r.path for r in kroki.requests] == ["/mermaid/svg"]


MYST_DIAGRAM = re.compile(
    r"^```\{kroki\} (?P<type>[a-z0-9]+)\n(?::[^\n]*\n)*\n(?P<source>(?:(?!```)[^\n]*\n)*)```$",
    re.M,
)
REST_DIAGRAM = re.compile(
    r"^\.\. kroki:: (?P<type>[a-z0-9]+)\n(?: +:[^\n]*\n)*\n(?P<source>(?:(?: +[^\n]*)?\n)*)```$",
    re.M,
)
IMAGE = re.compile(rf"^!\[[^\]]*\]\((?:{re.escape(RAW)}|\.\./)(?P<image>[^)]+)\)$", re.M)


def shown_diagrams() -> list[tuple[str, str, str]]:
    """Return the diagram type, the diagram source and the image's path for each documented image.

    An image shows the last example above it on its page.
    """
    shown = []
    for text in PAGES.values():
        diagrams = [*MYST_DIAGRAM.finditer(text), *REST_DIAGRAM.finditer(text)]
        for image in IMAGE.finditer(text):
            diagram = max((d for d in diagrams if d.end() < image.start()), key=re.Match.end)
            source = textwrap.dedent(diagram["source"]).removesuffix("\n")
            shown.append((diagram["type"], source, image["image"]))
    return shown


def test_each_documented_image_is_named_for_its_source():
    shown = shown_diagrams()
    sources = [source for _, source, _ in shown]

    assert shown
    assert len(set(sources)) == len(sources)
    for _, source, image in shown:
        digest = hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]
        assert re.fullmatch(rf"images/[a-z-]+-{digest}\.(png|svg)", image), (image, digest)


def without_code(text: str) -> str:
    """Return a page's text without its code blocks, whose lines can look like links or headings."""
    return re.sub(r"^(`{3,}).*?^\1$", "", text, flags=re.M | re.S)


def links(text: str) -> list[str]:
    """Return the target of each link and image on a page."""
    return re.findall(r"\]\(([^)\s]+)\)", without_code(text))


def anchors(text: str) -> list[str]:
    """Return the anchor that GitHub gives each heading of a page."""
    headings = re.findall(r"^#+ (.+)$", without_code(text), re.M)
    return [re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings]


@pytest.mark.parametrize("name", [*PAGES, "CONTRIBUTING.md", "SECURITY.md"])
def test_each_link_into_the_repository_leads_to_a_file_and_a_heading(name):
    broken = []
    for link in links((ROOT / name).read_text(encoding="utf-8")):
        target, _, anchor = link.partition("#")
        for prefix in (REPOSITORY, RAW):
            if target.startswith(prefix):
                path = ROOT / target.removeprefix(prefix)
                break
        else:
            if urlsplit(link).scheme:
                continue
            path = (ROOT / name).parent / target if target else ROOT / name
        if not path.is_file():
            broken.append(link)
        elif anchor and anchor not in anchors(path.read_text(encoding="utf-8")):
            broken.append(link)

    assert broken == []


def test_the_readme_links_to_every_page_by_an_absolute_address():
    targets = [link.partition("#")[0] for link in links(README)]

    # A relative link would break on PyPI.
    assert [target for target in targets if not urlsplit(target).scheme] == []
    assert DOCS
    assert {f"{REPOSITORY}{name}" for name in ["LICENSE", *DOCS]} <= set(targets)


def documented_table(first_header: str) -> tuple[list[str], list[list[str]]]:
    """Return the header and body rows of the only table whose header starts with first_header."""
    lines = DOCUMENTATION.splitlines()
    [start] = [i for i, line in enumerate(lines) if line.startswith(f"| {first_header} |")]
    table = []
    for line in [lines[start], *lines[start + 2 :]]:
        if not line.startswith("|"):
            break
        table.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return table[0], table[1:]


@pytest.fixture
def unbuilt_app(tmp_path):
    """Yield a Sphinx app with the documented conf.py lines.

    The app has loaded the extension and built nothing.
    """
    srcdir = write_project(tmp_path / "src", CONF, {"index.rst": "Empty\n=====\n"})
    app = SphinxTestApp("html", srcdir=srcdir)
    yield app
    app.cleanup()


def test_the_documented_settings_match_the_code(unbuilt_app):
    header, rows = documented_table("Setting")
    assert header == ["Setting", "Default", "Meaning"]
    documented = {name.strip("`"): default.strip("`") for name, default, _ in rows}

    values = unbuilt_app.config.values
    assert set(documented) == {name for name in values if name.startswith("kroki_")}
    for name, default in documented.items():
        assert values[name].default == ast.literal_eval(default)


NUMBERS = {
    "timeout": (r"Each connection attempt and each read waits at most (\d+) seconds\.", TIMEOUT),
    "pictures at once": (r"The build asks for at most (\d+) pictures at once\.", PICTURES_AT_ONCE),
    "requests to your own server": (r"gets up to (\d+) requests at once", PICTURES_AT_ONCE),
    "wait in a build": (r"the build tries once more after (\d+) seconds\.", RETRY_WAIT),
    "longest wait": (r"if the server asks for more than (\d+) seconds, the build", TIMEOUT),
    "wait in render()": (r"`render\(\)` tries once more after (\d+) seconds,", RETRY_WAIT),
}


@pytest.mark.parametrize(("sentence", "constant"), NUMBERS.values(), ids=NUMBERS.keys())
def test_the_documented_numbers_match_the_code(sentence, constant):
    assert re.findall(sentence, PROSE) == [f"{constant:g}"]


def test_the_documented_offline_example_fills_its_cache_directory(build, kroki, tmp_path):
    [directory] = re.findall(r'^kroki_cache_dir = "([^"]+)"$', CONF, re.M)
    page = ".. kroki:: mermaid\n   :alt: A flow.\n\n   graph TD; A-->B\n"
    srcdir = write_project(tmp_path / "src", CONF, {"index.rst": page})

    build(srcdir)

    # The documented conf.py lines also give Mermaid a PNG fallback.
    cached = sorted(p.suffix for p in (srcdir / directory).iterdir())
    assert cached == [".png", ".svg"]


@pytest.mark.parametrize("flag", ["-b", "-M"])
def test_the_documentation_names_where_sphinx_build_keeps_the_cache(kroki, tmp_path, flag):
    # The documentation says "With `-b`, it is `<output directory>/.doctrees/kroki`", and this finds the
    # part of the path below the placeholder.
    [below] = re.findall(rf"With `(?:sphinx-build )?{flag}`.*?`<[a-z ]+>(/[^`]+)`", PROSE)
    page = ".. kroki:: mermaid\n   :alt: A flow.\n\n   graph TD; A-->B\n"
    srcdir = write_project(tmp_path / "src", REST_CONF, {"index.rst": page})
    out = tmp_path / "out"

    command = [sys.executable, "-m", "sphinx", flag, "html", str(srcdir), str(out), "-q"]
    result = subprocess.run(
        [*command, "-D", f"kroki_url={kroki.url}"], capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr
    assert [path.suffix for path in Path(f"{out}{below}").iterdir()] == [".svg"]


def test_the_documented_cache_instructions_match_sphinx_build(kroki, tmp_path):
    assert "With `-M`, all builders share it." in PROSE
    assert "With `-b`, builders that write to different output directories don't." in PROSE
    [flag] = re.findall(r"delete it and build with `(-[a-z])`\.", PROSE)
    page = ".. kroki:: mermaid\n   :alt: A flow.\n\n   graph TD; A-->B\n"
    srcdir = write_project(tmp_path / "src", REST_CONF, {"index.rst": page})
    made = tmp_path / "made"

    def requests(*arguments) -> int:
        """Run sphinx-build and return how many requests it sent to the server."""
        before = len(kroki.requests)
        command = [sys.executable, "-m", "sphinx", *map(str, arguments), "-q"]
        subprocess.run([*command, "-D", f"kroki_url={kroki.url}"], check=True)
        return len(kroki.requests) - before

    assert requests("-M", "html", srcdir, made) == 1
    assert requests("-M", "dirhtml", srcdir, made) == 0
    assert requests("-b", "html", srcdir, tmp_path / "html") == 1
    assert requests("-b", "dirhtml", srcdir, tmp_path / "dirhtml") == 1
    # The flag alone draws nothing again, so the documented deletion is needed.
    assert requests("-M", "html", srcdir, made, flag) == 0
    changed = b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"/>'
    kroki.answer("/mermaid/svg", Answer(200, "image/svg+xml", changed))
    shutil.rmtree(made / "doctrees" / "kroki")
    assert requests("-M", "html", srcdir, made, flag) == 1
    # A request alone doesn't show that the new image replaced the old one in the output.
    [image] = (made / "html" / "_images").iterdir()
    assert image.read_bytes() == changed


def test_the_documented_options_match_the_directive(build, tmp_path):
    page = ".. kroki:: mermaid\n   :alt: A flow.\n   :wdth: 50%\n\n   graph TD; A-->B\n"
    srcdir = write_project(tmp_path / "src", REST_CONF, {"index.rst": page})

    with pytest.raises(DiagramError) as caught:
        build(srcdir)

    # The message for an unknown option lists every option the directive has.
    [listed] = re.findall(r"Options: (.+)\.$", str(caught.value))
    header, rows = documented_table("Option")
    assert header == ["Option", "Value", "Effect"]
    assert sorted(option.strip("`") for option, *_ in rows) == listed.split(", ")
    # Whoever comes from another Kroki extension reads which of its options to replace, and by what.
    header, rows = documented_table("In your pages now")
    assert header == ["In your pages now", "With sphinxext-kroki"]
    for now, then in rows:
        assert not set(re.findall(r":[a-z]+:", now)) & set(listed.split(", "))
        assert set(re.findall(r":[a-z]+:", then)) <= set(listed.split(", "))


DIAGRAM = "\n\n   graph TD; A-->B\n"
# Each row of the table on the page about the other extensions, with pages as they allow them.
OLD_FORMS = {
    "no alt text": [("index.rst", ".. kroki:: mermaid" + DIAGRAM)],
    "a file's name after `kroki`, or in `:filename:`": [
        ("index.rst", ".. kroki:: flow.mmd\n   :alt: A flow.\n"),
        ("index.rst", ".. kroki:: mermaid\n   :alt: A flow.\n   :filename: flow.mmd\n"),
    ],
    "`:type:`": [("index.rst", ".. kroki::\n   :alt: A flow.\n   :type: mermaid" + DIAGRAM)],
    "a short name for a type, such as `er` or `puml`": [
        ("index.rst", ".. kroki:: er\n   :alt: A flow." + DIAGRAM),
        ("index.rst", ".. kroki:: puml\n   :alt: A flow." + DIAGRAM),
    ],
    "a directive for one type, such as `.. uml::`, or a plain `mermaid` code block": [
        ("index.rst", ".. uml::\n   :alt: A flow." + DIAGRAM),
        ("index.rst", ".. mermaid::\n   :alt: A flow." + DIAGRAM),
        ("index.md", f"{FENCE}mermaid\ngraph TD; A-->B\n{FENCE}\n"),
    ],
    "`:name:`": [("index.rst", ".. kroki:: mermaid\n   :alt: A flow.\n   :name: flow" + DIAGRAM)],
    "`:format:`, or a format after `kroki`": [
        ("index.rst", ".. kroki:: mermaid\n   :alt: A flow.\n   :format: png" + DIAGRAM),
        ("index.rst", ".. kroki:: mermaid png\n   :alt: A flow." + DIAGRAM),
    ],
    "`:options:`": [
        ("index.rst", ".. kroki:: mermaid\n   :alt: A flow.\n   :options: theme" + DIAGRAM)
    ],
}


def test_the_documented_old_forms_are_the_table_s_rows():
    _, rows = documented_table("In your pages now")

    assert [now for now, _ in rows] == list(OLD_FORMS)


@pytest.mark.parametrize(
    ("form", "page_name", "text"),
    [(form, name, text) for form, pages in OLD_FORMS.items() for name, text in pages],
)
def test_an_old_form_stops_the_build_as_documented(build, tmp_path, form, page_name, text):
    # Both sentences stand on the page. The second one names the only row that is an exception.
    assert "The build stops at the first diagram that still has one of these old forms" in PROSE
    [exception] = re.findall(r"Only (\w+)s for one type and plain code blocks don't stop it", PROSE)
    title = "# Old\n\n" if page_name == "index.md" else "Old\n===\n\n"
    conf = CONF + 'myst_fence_as_directive = ["mermaid"]\n'
    srcdir = write_project(tmp_path / "src", conf, {page_name: title + text})

    if form.startswith(f"a {exception} for one type"):
        app = build(srcdir)
        assert "<img" not in (app.outdir / "index.html").read_text(encoding="utf-8")
        assert re.search(r"[Uu]nknown directive", app.warning.getvalue())
    else:
        with pytest.raises(DiagramError, match=r"^index\.rst:4: "):
            build(srcdir)


def test_the_settings_to_delete_are_unknown_here(unbuilt_app):
    # Sphinx says nothing about a setting in conf.py that no extension knows.
    [sentence] = re.findall(r"You can delete (.+?) from `conf\.py`", PROSE)
    settings = re.findall(r"`(kroki_\w+)`", sentence)

    assert settings
    assert [name for name in settings if name in unbuilt_app.config.values] == []


def test_the_documented_builder_table_matches_sphinx(unbuilt_app):
    header, rows = documented_table("Builder")
    diagram_types = [name.lower() for name in header[1:]]
    assert diagram_types == ["mermaid", "plantuml", "excalidraw"]
    builders = unbuilt_app.registry.builders
    for names, *cells in rows:
        listed = re.findall(r"`([a-z]+)`", names)
        assert listed
        for name in listed:
            accepted = list(builders[name].supported_image_types)
            for diagram_type, cell in zip(diagram_types, cells, strict=True):
                if not accepted:
                    expected = "source"
                else:
                    chosen = primary_format(diagram_type, accepted)
                    expected = chosen.upper() if chosen else "error"
                assert cell == expected, (name, diagram_type)


def test_the_documented_format_table_matches_the_code():
    [version] = re.findall(r"Kroki (v\d+\.\d+\.\d+) offers these formats", PROSE)
    header, rows = documented_table("Diagram types")
    assert [name.lower() for name in header[1:]] == list(FORMATS)
    documented = {}
    for types, *marks in rows:
        offered = tuple(name for name, mark in zip(FORMATS, marks, strict=True) if mark == "yes")
        for diagram_type in re.findall(r"`([a-z0-9]+)`", types):
            documented[diagram_type] = offered

    expected = {
        name: tuple(f for f in FORMATS if f in formats) for name, formats in KROKI_FORMATS.items()
    }
    assert documented == expected
    # formats.py names the Kroki release that its table was read from.
    formats_module = ROOT / "src" / "sphinxext" / "kroki" / "formats.py"
    assert f"Kroki {version}'s output formats" in formats_module.read_text(encoding="utf-8")


# Graphviz offers every format, so only the documented list decides whether its fallback is allowed.
# Excalidraw offers only SVG.
FALLBACKS = [("graphviz", output_format) for output_format in FORMATS] + [("excalidraw", "png")]


@pytest.mark.parametrize(
    ("diagram_type", "fallback"), FALLBACKS, ids=[f"{t}-{f}" for t, f in FALLBACKS]
)
def test_the_documented_fallback_rule_matches_the_code(build, tmp_path, diagram_type, fallback):
    [rule] = re.findall(
        r"A fallback must be (.+?), and Kroki must offer it for the diagram type\.", PROSE
    )
    allowed = re.findall(r"`([a-z]+)`", rule)
    srcdir = write_project(tmp_path / "src", REST_CONF, {"index.rst": "Empty\n=====\n"})
    setting = {"kroki_html_fallback_formats": {diagram_type: fallback}}

    if fallback in allowed and fallback in KROKI_FORMATS[diagram_type]:
        build(srcdir, **setting)
    else:
        with pytest.raises(ConfigError):
            build(srcdir, **setting)


def test_the_documented_install_commands_name_the_right_packages():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    commands = re.findall(r"(?:pip install|uv add) ([^\s`]+)", DOCUMENTATION)
    # Pages in Markdown need the last one.
    assert commands == [project["project"]["name"]] * 2 + ["myst-parser"]


def test_the_documented_requirements_match_pyproject():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    sentence = r"You need Python (\S+) or later and Sphinx (\S+) or later, below (\d+)\."
    [(python, lowest, below)] = re.findall(sentence, PROSE)
    assert project["project"]["requires-python"] == f">={python}"
    assert project["project"]["dependencies"] == [f"sphinx>={lowest},<{below}"]


def test_the_contributing_page_leaves_myst_parser_s_version_to_pyproject():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    contributing = " ".join((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8").split())

    # Dependabot raises the pin in pyproject.toml and no other file, so the page sends the reader
    # there and gives no number of its own.
    [sentence] = re.findall(r"[^.]*myst-parser.*?\.(?= |$)", contributing)
    assert "`pyproject.toml`" in contributing and not re.search(r"\d", sentence)
    assert any(pin.startswith("myst-parser==") for pin in project["dependency-groups"]["dev"])
