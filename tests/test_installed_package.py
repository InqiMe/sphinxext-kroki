"""The built package draws a diagram in an environment that holds nothing else.

The other tests import the code from ``src/``, or run beside the development tools. So they pass
even when the wheel lacks a file, or when ``pyproject.toml`` lacks a dependency that one of the
tools brings along. This test runs only when KROKI_PACKAGE_PYTHON names the Python of an environment
with nothing but the wheel, because making one needs the network.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
from conftest import KEY, REST_CONF, write_project

VARIABLE = "KROKI_PACKAGE_PYTHON"


@pytest.mark.skipif(VARIABLE not in os.environ, reason=f"set {VARIABLE} to try the built package")
def test_the_installed_package_draws_a_diagram(kroki, tmp_path):
    page = ".. kroki:: mermaid\n   :alt: A flow.\n\n   graph TD; A-->B\n"
    srcdir = write_project(tmp_path / "src", REST_CONF, {"index.rst": page})
    out = tmp_path / "out"

    # With -I, Python ignores PYTHONPATH and the working directory, so only the wheel can answer.
    python = [Path(os.environ[VARIABLE]).absolute(), "-I"]
    command = [*python, "-m", "sphinx", "-b", "html", "-D", f"kroki_url={kroki.url}", srcdir, out]
    result = subprocess.run(command, capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert [request.path for request in kroki.requests] == ["/mermaid/svg"]
    html = (out / "index.html").read_text(encoding="utf-8")
    [image] = re.findall(rf'src="(_images/{KEY}\.svg)"', html)
    assert (out / image).read_bytes().endswith(b"/mermaid/svg")
