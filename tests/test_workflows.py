"""Check seven things about the GitHub workflows.

Every line with ``uses:`` pins an action to a commit and names its version. Every workflow asks for
read rights at its top level, and each job has exactly the rights listed here. The ``run:`` lines of
the check workflow are the commands in CONTRIBUTING.md, apart from the install. In the release
workflow, ``pypi`` needs ``check``, and every download of an artifact names the ID that the build
gave it. The text that it cuts out of the changelog has no line break within a paragraph. The job
that tries the built package sets the variable that its test reads. The job that
tries the oldest Sphinx installs the lower bounds in pyproject.toml and runs the tests.
"""

from __future__ import annotations

import os
import re
import subprocess
import tomllib
from pathlib import Path

import yaml
from test_installed_package import VARIABLE

ROOT = Path(__file__).parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.y*ml"))
# A tag can be moved to other code, so only a full commit says what runs. The comment is what a
# reader and Dependabot take the version from.
PINNED = re.compile(r"\s*(?:- )?uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+")
# A job's own `permissions` replace the workflow's. None is a job without the key, which keeps the
# read rights of the top level.
JOB_RIGHTS = {
    "checks.yml": {"checks": None, "oldest": None, "package": None},
    "release.yml": {
        "build": None,
        "check": None,
        "pypi": {"id-token": "write"},
        "github-release": {"contents": "write"},
    },
}


def test_every_action_is_pinned_to_a_commit():
    lines = [
        line
        for path in WORKFLOWS
        for line in path.read_text(encoding="utf-8").splitlines()
        if "uses:" in line
    ]

    assert lines
    assert [line for line in lines if not PINNED.fullmatch(line)] == []


def test_each_job_has_exactly_the_rights_listed_here():
    workflows = {path.name: yaml.safe_load(path.read_text(encoding="utf-8")) for path in WORKFLOWS}
    top = {name: workflow.get("permissions") for name, workflow in workflows.items()}
    jobs = {
        name: {job: body.get("permissions") for job, body in workflow["jobs"].items()}
        for name, workflow in workflows.items()
    }

    # Without the top-level key, a job with none of its own gets the repository's default rights,
    # which can include writing.
    assert top == dict.fromkeys(JOB_RIGHTS, {"contents": "read"})
    assert jobs == JOB_RIGHTS


def test_the_checks_run_the_documented_commands():
    contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    [section] = re.findall(r"^## Running the tests\n(.*?)(?=^## |\Z)", contributing, re.M | re.S)
    documented = [
        *re.findall(r"^```bash\n(.*?)\n```$", section, re.M | re.S),
        *re.findall(r"`(ruff [^`]+)`", section),
    ]
    checks = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(checks)["jobs"]["checks"]["steps"]
    run = [step["run"] for step in steps if "run" in step]

    assert [command for command in run if not command.startswith("uv pip install ")] == documented


def test_the_oldest_supported_sphinx_is_checked():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    checks = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(checks)["jobs"]
    steps = jobs["oldest"]["steps"]
    [python] = [
        step["with"]["python-version"]
        for step in steps
        if step.get("uses", "").startswith("astral-sh/setup-uv@")
    ]
    run = [step["run"] for step in steps if "run" in step]
    [sphinx] = re.findall(r'"sphinx==([\d.]+)\.\*"', "\n".join(run))
    [tests] = [s["run"] for s in jobs["checks"]["steps"] if "pytest" in s.get("run", "")]

    # The other jobs get the newest Sphinx for their Python, so only this pin tries the lower bound.
    assert project["project"]["requires-python"] == f">={python}"
    [requirement] = project["project"]["dependencies"]
    assert requirement.startswith(f"sphinx>={sphinx},")
    # An install alone would pass without trying anything.
    assert tests in run


def test_the_package_job_names_the_variable_that_its_test_reads():
    checks = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(checks)["jobs"]["package"]["steps"]
    [step] = [step for step in steps if "test_installed_package.py" in step.get("run", "")]

    # Under any other name, the test would be skipped and the job would pass without trying anything.
    assert list(step["env"]) == [VARIABLE]


def test_the_upload_waits_for_the_check_and_takes_the_built_files():
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(release)["jobs"]
    downloads = [
        step.get("with")
        for job in jobs.values()
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/download-artifact@")
    ]

    assert "check" in jobs["pypi"]["needs"]
    # By name, a job would also take an artifact that had replaced the one from the build.
    assert downloads
    built = {"artifact-ids": "${{ needs.build.outputs.artifact-id }}"}
    assert downloads == [built] * len(downloads)


def test_the_text_of_a_release_has_no_line_break_within_a_paragraph(tmp_path):
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(release)["jobs"]["build"]["steps"]
    [cut] = [step["run"] for step in steps if "CHANGELOG.md" in step.get("run", "")]
    # Until a release is named, its lines stand under "Unreleased".
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    changelog = re.sub(r"^## .*", "## 9.9.9 (2027-01-01)", changelog, count=1, flags=re.M)
    (tmp_path / "CHANGELOG.md").write_text(changelog, encoding="utf-8")

    environment = os.environ | {"TAG": "v9.9.9"}
    subprocess.run(["bash", "-e", "-c", cut], cwd=tmp_path, env=environment, check=True)

    [section] = re.findall(r"^## 9\.9\.9 .*?\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
    notes = (tmp_path / "notes.md").read_text(encoding="utf-8")
    assert notes.split() == section.split()
    # GitHub shows each line break in the text of a release. So a line that follows another one
    # directly has to be the start of a list item.
    assert re.findall(r"(?<=\S\n) *(?!(?:-|\d+\.) )\S.*", notes) == []
