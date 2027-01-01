"""Test the request that render() sends, the answers it accepts, and its cache."""

from __future__ import annotations

import os
import re
import socket
import stat
import threading
import time
from email.utils import formatdate
from pathlib import Path
from xml.etree import ElementTree

import pytest
from conftest import CUT_OFF, FILES, KEY, Answer

from sphinxext.kroki import __version__
from sphinxext.kroki import render as render_module
from sphinxext.kroki.render import CacheWriteError, RenderError, render

SOURCE = "digraph { a -> b }"

# A real answer, byte for byte. Kroki 0.39.0 drew it from the Mermaid source
# 'flowchart LR\n A[Install] --> B[Use]\n click A href "https://example.org/a?b=1&c=2"\n'.
MERMAID_LINK = (Path(__file__).parent / "data" / "mermaid-link.svg").read_bytes()


def run(kroki, cache_dir: Path, **changes):
    arguments = {
        "diagram_type": "graphviz",
        "output_format": "svg",
        "source": SOURCE,
        "server": kroki.url,
        "timeout": 5,
    }
    arguments.update(changes)
    return render(**arguments, cache_dir=cache_dir)


@pytest.mark.parametrize("output_format", ["svg", "png", "pdf", "jpeg"])
def test_a_miss_makes_one_request_and_caches_the_file(kroki, tmp_path, output_format):
    path = run(kroki, tmp_path / "cache", output_format=output_format)

    assert path.parent == tmp_path / "cache"
    assert re.fullmatch(rf"{KEY}\.{output_format}", path.name)
    assert path.read_bytes() == FILES[output_format][1] + f"/graphviz/{output_format}".encode()
    [request] = kroki.requests
    assert request.path == f"/graphviz/{output_format}"
    assert request.body == SOURCE.encode()
    assert request.headers["Content-Type"] == "text/plain; charset=utf-8"
    assert request.headers["User-Agent"] == f"sphinxext-kroki/{__version__}"


def test_a_hit_makes_no_request(kroki, tmp_path):
    first = run(kroki, tmp_path)
    second = run(kroki, tmp_path)

    assert first == second
    assert len(kroki.requests) == 1


# People commit these files, so another name would break their builds. The digests were worked out
# with sha256sum from {"format":"svg","source":"<the source>","type":"graphviz"} in UTF-8.
PROMISED_NAMES = {
    "digraph { a -> b }": "c23810debaefcb438cc0d579ced90790d0253a7beab7091c4b1cef1125d2b579.svg",
    "digraph { ü -> b }": "8440bf0f6b277e07a2c5a5241d74bdd6354223ab5ada4cd0cca0c2f4ebcea223.svg",
}


@pytest.mark.parametrize(("source", "name"), PROMISED_NAMES.items(), ids=["ASCII", "other letters"])
def test_the_file_name_of_a_picture_is_a_promise(kroki, tmp_path, source, name):
    assert run(kroki, tmp_path, source=source).name == name


ADDRESSES = [
    ("trailing slash", "/", "/graphviz/svg"),
    ("path prefix", "/kroki", "/kroki/graphviz/svg"),
]


@pytest.mark.parametrize(
    ("suffix", "path"), [row[1:] for row in ADDRESSES], ids=[row[0] for row in ADDRESSES]
)
def test_the_request_goes_below_the_address(kroki, tmp_path, suffix, path):
    run(kroki, tmp_path, server=kroki.url + suffix)

    assert [request.path for request in kroki.requests] == [path]


def test_each_part_of_the_request_changes_the_key(kroki, tmp_path):
    paths = [
        run(kroki, tmp_path),
        run(kroki, tmp_path, diagram_type="dot"),
        run(kroki, tmp_path, output_format="png"),
        run(kroki, tmp_path, source="digraph { b -> a }"),
    ]

    # Compare the stems, because the extension alone would keep two paths apart even if the format
    # were left out of the key.
    assert len({path.stem for path in paths}) == 4


def test_without_a_server_only_a_kept_picture_is_returned(kroki, tmp_path):
    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path, server=None)

    assert str(caught.value) == "the picture is not in the cache, and there is no server to draw it"
    kept = run(kroki, tmp_path)
    assert run(kroki, tmp_path, server=None) == kept
    assert len(kroki.requests) == 1


MERMAID_ERROR = (
    b"Error 400: SyntaxError: Parse error on line 2:\n"
    b"graph TD; A-->\n"
    b"--------------^\n"
    b"Expecting 'EOF'\n"
    b"    at Worker._convert (file:///usr/local/kroki/src/worker.js:91:15)\n"
)

FAILURES = [
    (
        "syntax error",
        Answer(400, "text/plain", MERMAID_ERROR),
        "HTTP 400:\nSyntaxError: Parse error on line 2:\ngraph TD; A-->\n--------------^\nExpecting 'EOF'",
        1,
    ),
    ("not found", Answer(404, "text/plain", b"Error 404: Not Found"), "HTTP 404:\nNot Found", 1),
    (
        "redirect",
        Answer(301, "text/html", b"", headers={"Location": "https://kroki.example/graphviz/svg"}),
        "HTTP 301: redirected to https://kroki.example/graphviz/svg; redirects are not followed",
        1,
    ),
    (
        "wrong content type",
        Answer(200, "text/html; charset=utf-8", b"<html>portal</html>"),
        "the answer has content type text/html, not image/svg+xml",
        1,
    ),
    ("not 200", Answer(203, "image/svg+xml", b"<svg/>"), "HTTP 203, not 200", 1),
    ("empty body", Answer(200, "image/svg+xml", b""), "the answer is empty", 1),
    ("cut-off body", CUT_OFF, "IncompleteRead", 2),
]


@pytest.mark.parametrize(
    ("answer", "expected", "requests"),
    [row[1:] for row in FAILURES],
    ids=[row[0] for row in FAILURES],
)
def test_an_unusable_answer_is_an_error_and_caches_nothing(
    kroki, tmp_path, answer, expected, requests
):
    kroki.answer("/graphviz/svg", answer)
    cache_dir = tmp_path / "cache"

    with pytest.raises(RenderError) as caught:
        run(kroki, cache_dir)

    message = str(caught.value)
    assert expected in message
    assert "    at " not in message  # No message carries Mermaid's stack trace.
    assert not cache_dir.exists() or not list(cache_dir.iterdir())
    assert len(kroki.requests) == requests


SECOND_TRIES = [
    ("408", Answer(408, "text/plain", b"Error 408: too slow"), 5),
    ("429", Answer(429, "text/plain", b"Error 429: slow down"), 5),
    ("500", Answer(500, "text/plain", b"Error 500: boom"), 5),
    ("503", Answer(503, "text/plain", b"Error 503: busy"), 5),
    ("cut-off body", CUT_OFF, 5),
    # The usual wait of 2 seconds is longer than this timeout. That alone is no reason to give up.
    ("cut-off body and a short timeout", CUT_OFF, 1),
]


@pytest.mark.parametrize(
    ("first", "timeout"),
    [row[1:] for row in SECOND_TRIES],
    ids=[row[0] for row in SECOND_TRIES],
)
def test_a_second_try_gets_the_picture(kroki, tmp_path, monkeypatch, first, timeout):
    waits = []
    monkeypatch.setattr(render_module, "RETRY_WAIT", 2.0)
    monkeypatch.setattr(render_module, "sleep", waits.append)
    good = Answer(200, "image/svg+xml", b"<svg/>")
    kroki.answer("/graphviz/svg", first, good)

    path = run(kroki, tmp_path, timeout=timeout)

    assert path.read_bytes() == b"<svg/>"
    assert len(kroki.requests) == 2
    assert waits == [2.0]


def http_date(seconds: float) -> str:
    """Return the date this many seconds from now, as an HTTP header writes it."""
    return formatdate(time.time() + seconds, usegmt=True)


# Each row has a function for the header, so that a date is counted from the moment of the test.
WAITS = [
    ("seconds", lambda: {"Retry-After": "4"}, 4, 4),
    # HTTP dates have no fractions of a second, so up to one second is lost.
    ("date", lambda: {"Retry-After": http_date(5)}, 3, 5),
    (
        "date without a time zone",
        lambda: {"Retry-After": http_date(5).removesuffix(" GMT")},
        3,
        5,
    ),
    ("date that has passed", lambda: {"Retry-After": http_date(-5)}, 2, 2),
    ("zero", lambda: {"Retry-After": "0"}, 2, 2),
    ("neither a number nor a date", lambda: {"Retry-After": "soon"}, 2, 2),
    (
        "date that Python cannot hold",
        lambda: {"Retry-After": "Sun, 27 Dec 99999999999999999999 10:00:00 GMT"},
        2,
        2,
    ),
    ("no header", dict, 2, 2),
]


@pytest.mark.parametrize(
    ("headers", "shortest", "longest"), [row[1:] for row in WAITS], ids=[row[0] for row in WAITS]
)
def test_the_wait_follows_the_server(kroki, tmp_path, monkeypatch, headers, shortest, longest):
    waits = []
    monkeypatch.setattr(render_module, "RETRY_WAIT", 2.0)
    monkeypatch.setattr(render_module, "sleep", waits.append)
    busy = Answer(503, "text/plain", b"Error 503: busy", headers=headers())
    kroki.answer("/graphviz/svg", busy, Answer(200, "image/svg+xml", b"<svg/>"))

    run(kroki, tmp_path)

    [wait] = waits
    assert shortest <= wait <= longest


def test_a_wait_longer_than_the_timeout_cancels_the_second_try(kroki, tmp_path, monkeypatch):
    waits = []
    monkeypatch.setattr(render_module, "sleep", waits.append)
    busy = Answer(429, "text/plain", b"Error 429: slow down", headers={"Retry-After": "120"})
    kroki.answer("/graphviz/svg", busy)

    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path)

    assert str(caught.value) == "HTTP 429:\nslow down\nThe server asks to wait 120 seconds."
    assert len(kroki.requests) == 1
    assert waits == []


def test_a_long_error_text_is_cut_to_2000_characters(kroki, tmp_path):
    kroki.answer("/graphviz/svg", Answer(400, "text/plain", b"Error 400: " + b"x" * 5000))

    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path)

    assert str(caught.value) == "HTTP 400:\n" + "x" * 2000


def test_control_characters_in_an_error_text_become_replacement_characters(kroki, tmp_path):
    body = b"Error 400: bad \x1b[31mred\x1b[0m\rspoofed\n\tindented\n"
    kroki.answer("/graphviz/svg", Answer(400, "text/plain", body))

    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path)

    expected = "HTTP 400:\nbad �[31mred�[0m�spoofed\n\tindented"
    assert str(caught.value) == expected


SERVER_TEXT = [
    (
        "location",
        Answer(301, "text/html", b"", headers={"Location": "https://kroki.example/\x1b[31mx"}),
        "redirected to https://kroki.example/�[31mx;",
    ),
    (
        "content type",
        Answer(200, "image/sv\x1bg+xml", b"<svg/>"),
        "content type image/sv�g+xml, not",
    ),
]


@pytest.mark.parametrize(
    ("answer", "expected"), [(a, e) for _, a, e in SERVER_TEXT], ids=[i for i, _, _ in SERVER_TEXT]
)
def test_server_text_outside_the_error_body_is_made_printable(kroki, tmp_path, answer, expected):
    kroki.answer("/graphviz/svg", answer)

    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path)

    assert expected in str(caught.value)
    assert "\x1b" not in str(caught.value)


def test_a_raw_status_line_is_made_printable(tmp_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(5)
        port = listener.getsockname()[1]

        def answer_with_garbage():
            for _ in range(2):
                connection, _ = listener.accept()
                with connection:
                    connection.recv(65536)
                    connection.sendall(b"HTTP/1.1 \x1b[31mred\r\n\r\n")

        thread = threading.Thread(target=answer_with_garbage)
        thread.start()
        with pytest.raises(RenderError) as caught:
            render(
                "graphviz",
                "svg",
                SOURCE,
                server=f"http://127.0.0.1:{port}",
                cache_dir=tmp_path,
                timeout=5,
            )
        thread.join()

    assert str(caught.value).endswith("�[31mred")


def test_crlf_line_ends_in_an_error_text_stay_line_breaks(kroki, tmp_path):
    kroki.answer("/graphviz/svg", Answer(502, "text/plain", b"Error 502: one\r\ntwo\r\n"))

    with pytest.raises(RenderError) as caught:
        run(kroki, tmp_path)

    assert str(caught.value) == "HTTP 502:\none\ntwo"


MALFORMED_REQUESTS = [
    ("server without a scheme", lambda url: {"server": "kroki.io"}),
    ("non-ASCII server path", lambda url: {"server": url + "/ü"}),
    ("non-ASCII diagram type", lambda url: {"diagram_type": "grüph"}),
    ("lone surrogate in the source", lambda url: {"source": "digraph { \ud800 }"}),
]


@pytest.mark.parametrize(
    "changes", [c for _, c in MALFORMED_REQUESTS], ids=[i for i, _ in MALFORMED_REQUESTS]
)
def test_a_malformed_request_is_an_error_and_caches_nothing(kroki, tmp_path, changes):
    with pytest.raises(RenderError):
        run(kroki, tmp_path / "cache", **changes(kroki.url))

    assert not (tmp_path / "cache").exists() or not list((tmp_path / "cache").iterdir())


@pytest.mark.parametrize(
    ("umask", "mode"), [(0o022, 0o644), (0o077, 0o600)], ids=["umask-022", "umask-077"]
)
def test_a_cache_file_has_the_mode_the_umask_gives(kroki, tmp_path, umask, mode):
    previous = os.umask(umask)
    try:
        path = run(kroki, tmp_path / "cache")
    finally:
        os.umask(previous)

    assert stat.S_IMODE(path.stat().st_mode) == mode


def test_a_slow_answer_times_out(kroki, tmp_path):
    kroki.answer("/graphviz/svg", Answer(200, "image/svg+xml", b"<svg/>", delay=3.0))

    with pytest.raises(RenderError, match="timed out"):
        render("graphviz", "svg", SOURCE, server=kroki.url, cache_dir=tmp_path, timeout=0.5)


def test_a_refused_connection_is_an_error(tmp_path):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    with pytest.raises(RenderError, match="no usable answer from"):
        render(
            "graphviz",
            "svg",
            SOURCE,
            server=f"http://127.0.0.1:{port}",
            cache_dir=tmp_path,
            timeout=5,
        )


def test_a_cache_directory_that_cannot_be_created_is_an_error(kroki, tmp_path):
    blocker = tmp_path / "a-file"
    blocker.write_text("not a directory")

    with pytest.raises(CacheWriteError, match="cannot write the cache file"):
        run(kroki, blocker / "cache")


def test_a_failed_rename_is_an_error_and_leaves_no_temporary_file(kroki, tmp_path):
    cache_dir = tmp_path / "cache"
    target = run(kroki, cache_dir)
    target.unlink()
    target.mkdir()  # A directory under the target's name makes os.replace() fail after the write.

    with pytest.raises(CacheWriteError, match="cannot write the cache file"):
        run(kroki, cache_dir)

    assert [path.name for path in cache_dir.iterdir()] == [target.name]


LINKED = [
    ("the real answer", MERMAID_LINK),
    ("a label that names the declaration", MERMAID_LINK.replace(b"Install", b"xmlns:xlink")),
]


@pytest.mark.parametrize("body", [b for _, b in LINKED], ids=[i for i, _ in LINKED])
def test_a_mermaid_diagram_with_a_link_is_kept_as_well_formed_xml(kroki, tmp_path, body):
    with pytest.raises(ElementTree.ParseError, match="unbound prefix"):
        ElementTree.fromstring(body)  # This is what browsers stumble over.
    kroki.answer("/mermaid/svg", Answer(200, "image/svg+xml", body))

    kept = run(kroki, tmp_path, diagram_type="mermaid").read_bytes()

    [link] = ElementTree.fromstring(kept).iter("{http://www.w3.org/2000/svg}a")
    assert link.get("{http://www.w3.org/1999/xlink}href") == "https://example.org/a?b=1&c=2"
    # The declaration is the only change.
    assert kept.replace(b' xmlns:xlink="http://www.w3.org/1999/xlink"', b"", 1) == body


NOTHING_TO_REPAIR = [
    (
        "xlink declared and used",
        "svg",
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        b'<a xlink:href="https://example.org"/></svg>',
    ),
    (
        "xlink not used",
        "svg",
        b'<svg xmlns="http://www.w3.org/2000/svg"><a href="https://example.org"/></svg>',
    ),
    (
        "xlink only in the text of a label",
        "svg",
        b'<svg xmlns="http://www.w3.org/2000/svg"><text>Use xlink:href here</text></svg>',
    ),
    ("PNG that holds the same words", "png", b'\x89PNG\r\n\x1a\n<svg xlink:href="">'),
]


@pytest.mark.parametrize(
    ("output_format", "body"),
    [(f, b) for _, f, b in NOTHING_TO_REPAIR],
    ids=[i for i, _, _ in NOTHING_TO_REPAIR],
)
def test_a_file_with_nothing_to_repair_is_kept_byte_for_byte(kroki, tmp_path, output_format, body):
    kroki.answer(f"/graphviz/{output_format}", Answer(200, FILES[output_format][0], body))

    assert run(kroki, tmp_path, output_format=output_format).read_bytes() == body


def test_an_unknown_output_format_is_a_value_error(kroki, tmp_path):
    with pytest.raises(ValueError, match="unknown output format 'txt'"):
        run(kroki, tmp_path, output_format="txt")

    assert kroki.requests == []
