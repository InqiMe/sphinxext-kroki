"""Render one diagram through Kroki, with an atomic cache keyed by the diagram.

This module needs only the standard library. Sphinx reaches it through the extension, and any
other program may call :func:`render` itself.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import urllib.error
import urllib.request
from datetime import UTC, datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from pathlib import Path
from time import sleep

from sphinxext.kroki import __version__
from sphinxext.kroki.formats import MIME_TYPES

RETRY_WAIT = 2.0
"""The seconds before the second try, unless the server asks for a longer wait."""

_ERROR_TEXT_LIMIT = 2000
_NO_SERVER = "the picture is not in the cache, and there is no server to draw it"


class RenderError(Exception):
    """Kroki gave no usable file for a diagram, or the cache could not keep it."""


class CacheWriteError(RenderError):
    """The cache could not keep the file that Kroki sent."""


class _PassingError(RenderError):
    """The same request may succeed a little later.

    ``retry_after`` holds the seconds that the server asks to wait, or 0 if it doesn't say.
    """

    def __init__(self, message: str, retry_after: float = 0) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class _ServerUnavailableError(_PassingError):
    """The server gave no complete answer, or is too busy or down for any diagram."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """This handler refuses every redirect.

    To follow a redirect, urllib would turn the POST into a GET, and Kroki's answer would mislead.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def render(
    diagram_type: str,
    output_format: str,
    source: str,
    *,
    server: str | None,
    cache_dir: Path,
    timeout: float,
) -> Path:
    """Return the file of a diagram rendered by Kroki, rendering it only on a cache miss.

    The cache key is the SHA-256 of the diagram type, the output format and the diagram source. The
    server's address isn't part of it, so a picture that one server drew is returned for any other
    address too. A file under its final name is always complete, because it is written to a unique
    temporary file first, synced, and then renamed into place.

    If the server is busy, fails, or gives no complete answer, the request is sent once more after
    :data:`RETRY_WAIT` seconds, or later if the server asks for it.

    Args:
        diagram_type: Kroki's name for the diagram language, such as ``mermaid``.
        output_format: One of ``svg``, ``png``, ``pdf`` and ``jpeg``.
        source: The diagram source.
        server: The Kroki server's address, such as ``https://kroki.io``, with an optional path.
            With ``None``, no server is asked, and only a picture that is in the cache is returned.
        cache_dir: The cache directory, which is created if it is missing.
        timeout: Seconds to wait for the connection and for each read. If the server asks to wait
            longer than this before the second try, there is none.

    Returns:
        The path ``<cache_dir>/<cache key>.<output_format>``.

    Raises:
        ValueError: If ``output_format`` is not one of the four output formats.
        RenderError: If Kroki cannot be reached or answers anything but the file, or if the
            picture is missing and ``server`` is ``None``.
        CacheWriteError: If the cache file cannot be written. It is a ``RenderError`` too.
    """
    try:
        mime_type = MIME_TYPES[output_format]
    except KeyError:
        known = ", ".join(MIME_TYPES)
        message = f"unknown output format {output_format!r}; expected one of {known}"
        raise ValueError(message) from None
    target = cache_file(diagram_type, output_format, source, cache_dir=cache_dir)
    if target.is_file():
        return target
    if server is None:
        raise RenderError(_NO_SERVER)
    url = f"{server.rstrip('/')}/{diagram_type}/{output_format}"
    body = _fetch(url, source, mime_type, timeout)
    if output_format == "svg":
        body = _declare_xlink(body)
    _write_atomically(target, body)
    return target


def cache_file(diagram_type: str, output_format: str, source: str, *, cache_dir: Path) -> Path:
    """Return the path where :func:`render` keeps this picture, whether or not it is there."""
    request = {"format": output_format, "source": source, "type": diagram_type}
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    # The surrogatepass handler lets a lone surrogate in the source through here. It must reach
    # the request, which refuses it.
    key = hashlib.sha256(encoded.encode("utf-8", errors="surrogatepass")).hexdigest()
    return Path(cache_dir) / f"{key}.{output_format}"


def _fetch(url: str, source: str, mime_type: str, timeout: float) -> bytes:
    """Return the file that the server draws, with a second try if the first error may pass."""
    try:
        return _fetch_once(url, source, mime_type, timeout)
    except _PassingError as error:
        if error.retry_after > timeout:
            seconds = math.ceil(error.retry_after)
            message = f"{error}\nThe server asks to wait {seconds} seconds."
            raise type(error)(message, error.retry_after) from error
        wait = max(RETRY_WAIT, error.retry_after)
    sleep(wait)
    return _fetch_once(url, source, mime_type, timeout)


def _fetch_once(url: str, source: str, mime_type: str, timeout: float) -> bytes:
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        request = urllib.request.Request(
            url,
            data=source.encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "text/plain; charset=utf-8",
                "User-Agent": f"sphinxext-kroki/{__version__}",
            },
        )
        with opener.open(request, timeout=timeout) as response:
            status = response.status
            content_type = response.headers.get_content_type()
            body = response.read()
    except urllib.error.HTTPError as error:
        raise _http_error(error) from error
    # OSError includes URLError and TimeoutError.
    except (HTTPException, OSError) as error:
        raise _ServerUnavailableError(_no_answer_text(url, error)) from error
    # An address without a scheme and text that the request line cannot encode (UnicodeEncodeError)
    # are a ValueError. The same request would fail again.
    except ValueError as error:
        raise RenderError(_no_answer_text(url, error)) from error
    if status != 200:
        raise RenderError(f"HTTP {status}, not 200")
    if content_type != mime_type:
        content_type = _printable(content_type)
        raise RenderError(f"the answer has content type {content_type}, not {mime_type}")
    if not body:
        raise RenderError("the answer is empty")
    return body


def _no_answer_text(url: str, error: Exception) -> str:
    return f"no usable answer from {url}: {_printable(str(error)).strip()}"


def _http_error(error: urllib.error.HTTPError) -> RenderError:
    text = _http_error_text(error)
    if error.code in (429, 502, 503, 504):
        return _ServerUnavailableError(text, _retry_after(error.headers))
    # Kroki answers 408 when it took too long to draw the diagram. Like a 500, that may pass, or it
    # may be the fault of this one diagram.
    if error.code == 408 or 500 <= error.code < 600:
        return _PassingError(text, _retry_after(error.headers))
    return RenderError(text)


def _retry_after(headers: Message) -> float:
    """Return the seconds that ``Retry-After`` asks for, or 0 if it is missing or unreadable.

    The header holds whole seconds or a date. A date that has passed gives a negative number.
    """
    value = headers.get("Retry-After", "")
    try:
        return int(value)
    except ValueError:
        pass
    try:
        date = parsedate_to_datetime(value)
    # Python 3.11 and 3.12 raise an OverflowError for a year with too many digits.
    except (OverflowError, ValueError):
        return 0
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)
    return (date - datetime.now(UTC)).total_seconds()


def _http_error_text(error: urllib.error.HTTPError) -> str:
    if 300 <= error.code < 400:
        location = _printable(str(error.headers.get("Location")))
        return f"HTTP {error.code}: redirected to {location}; redirects are not followed"
    try:
        body = error.read()
    except (OSError, HTTPException):
        body = b""
    text = _kroki_error_text(body, error.code)
    return f"HTTP {error.code}:\n{text}" if text else f"HTTP {error.code}"


def _printable(text: str) -> str:
    """Make text from the server safe to print.

    A CRLF becomes a line feed. Tabs and line feeds stay, and every other character that
    ``str.isprintable()`` rejects becomes the replacement character U+FFFD. That method rejects the
    Unicode categories Other and Separator, except the ASCII space. So besides the control
    characters, characters such as a no-break space or a zero-width space are replaced too.

    Otherwise escape sequences and lone carriage returns would reach the terminal that shows the
    message. A replacement, unlike a deletion, keeps a caret line aligned and shows that a
    character was there.
    """
    text = text.replace("\r\n", "\n")
    return "".join(c if c in "\n\t" or c.isprintable() else "�" for c in text)


def _kroki_error_text(body: bytes, status: int) -> str:
    text = _printable(body.decode("utf-8", errors="replace")).strip()
    prefix = f"Error {status}: "
    if text.startswith(prefix):
        text = text[len(prefix) :]
    lines = []
    for line in text.splitlines():
        if line.startswith("    at "):
            break
        lines.append(line)
    return "\n".join(lines).strip()[:_ERROR_TEXT_LIMIT]


def _declare_xlink(body: bytes) -> bytes:
    """Return an SVG with the prefix ``xlink`` declared if the SVG uses it.

    Mermaid writes the link of a diagram as ``<a xlink:href="…">`` and never declares the prefix.
    A browser reads the SVG of an ``<img>`` as XML, so it refuses the whole file and shows a
    broken picture.
    """
    # Only attributes count, because the text of a label may name the prefix too.
    if not re.search(rb"\sxlink:[a-z]+=", body) or b"xmlns:xlink=" in body:
        return body
    return body.replace(b"<svg", b'<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)


def _write_atomically(target: Path, body: bytes) -> None:
    # The mode is 0666 less the umask, as for any file. mkstemp would fix it at 0600.
    temporary = target.parent / f".{secrets.token_hex(16)}.part"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except OSError as error:
        raise CacheWriteError(f"cannot write the cache file {target}: {error}") from error
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(body)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, target)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise CacheWriteError(f"cannot write the cache file {target}: {error}") from error
