"""The project is DefaultPick (decision 0023). The old name, StackPicks, stays only where
changing it would alter recorded data, the published benchmark's inputs or dated records."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD = re.compile(r"stackpicks", re.IGNORECASE)

# Recorded data, benchmark inputs and dated records.
KEPT_PATHS = (
    "traces/",
    "scenarios/",
    "fixtures/",
    "images/",
    "infra/harbor/",
    "tests/data/",
    "docs/decisions/",
    "docs/prior-art/",
    "docs/studies/001-picked-vs-works/plan.md",
    "docs/studies/001-picked-vs-works/results/",
    "legacy/",  # the last `stackpicks` release, which points here
    ".github/workflows/retire-stackpicks.yml",
    "tests/test_name.py",
)
# Names the kept files define, or that recorded files hold.
KEPT_TOKENS = re.compile(
    r"stackpicks_version|STACKPICKS_(?:SETUP_STEP|APP_START)|\.stackpicks-links\.json"
    r"|[\w-]*stackpicks-[\w-]*(?:test|0000|fake|secret|verify|cachestores)[\w-]*"
    r"|stackpicks-(?:ca\.pem|m0)|stackpicks/m0-hello|\w*stackpickstest\w*"
    r"|bws-stackpicks|stackpicks-sample"  # a keychain entry and a repo that keep their names
    r"|mcp__stackpicks__\w+|\('stackpicks', 'connected'\)"  # the recorded session M8 replays
    r"|stackpicks\.local|chromium\.d/stackpicks",
    re.IGNORECASE,
)
# "formerly StackPicks" and the old package, where a reader needs them.
FORMER = re.compile(r"(?:formerly|was called|renamed from|old name)[^\n]*stackpicks", re.IGNORECASE)


def _living_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    mine = (".claude/", "docs/SETUP1.md")
    return [f for f in out if not f.startswith(KEPT_PATHS + mine) and (ROOT / f).is_file()]


def test_package_and_command_have_the_new_name() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert project["name"] == "defaultpick"
    assert project["scripts"] == {"defaultpick": "defaultpick.cli:app"}


def test_old_name_is_gone_from_living_files() -> None:
    left: list[str] = []
    for f in _living_files():
        if OLD.search(f):
            left.append(f"{f} (file name)")
        try:
            text = (ROOT / f).read_text()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if OLD.search(KEPT_TOKENS.sub("", FORMER.sub("", line))):
                left.append(f"{f}:{n}: {line.strip()[:100]}")
    assert not left, f"{len(left)} left:\n" + "\n".join(left[:40])


@pytest.mark.parametrize("folder", ["scenarios", "images", "fixtures", "traces"])
def test_benchmark_inputs_and_recordings_are_not_renamed(folder: str) -> None:
    hits = subprocess.run(
        ["git", "grep", "-il", "defaultpick", "--", folder],
        cwd=ROOT,
        capture_output=True,
        text=True,
    ).stdout
    assert hits == ""


def test_old_command_still_works_and_points_here(tmp_path: Path) -> None:
    code = "import sys, stackpicks; sys.argv = ['stackpicks', 'scenarios']; stackpicks.main()"
    r = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ROOT / "legacy" / "stackpicks" / "src")},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr
    assert "email/ts-next" in r.stdout
    assert "stackpicks is now defaultpick" in r.stderr
