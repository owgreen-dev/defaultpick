"""The PyPI package must work without the repo: it carries the scenarios, starter apps,
images, proxy config and recorded results (decision 0022)."""

from __future__ import annotations

import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from click import unstyle
from typer.testing import CliRunner

from defaultpick import paths
from defaultpick.cli import app

ROOT = Path(__file__).resolve().parent.parent
STUDY = "docs/studies/001-picked-vs-works/results/study.json"
BUNDLED = ("scenarios", "fixtures", "images", "infra/litellm", STUDY)


# --- where the data is ----------------------------------------------------------------------


def test_source_checkout_uses_the_repo() -> None:
    assert paths.data_root() == ROOT
    assert paths.from_source()


def test_installed_package_uses_its_own_data(tmp_path: Path) -> None:
    pkg = tmp_path / "lib" / "site-packages" / "defaultpick"
    pkg.mkdir(parents=True)
    assert paths.data_root(pkg) == pkg / "_data"


def test_a_neighbouring_scenarios_folder_is_not_mistaken_for_the_repo(tmp_path: Path) -> None:
    pkg = tmp_path / "src" / "defaultpick"
    pkg.mkdir(parents=True)
    (tmp_path / "scenarios").mkdir()
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "someone-else"\n')
    assert paths.data_root(pkg) == pkg / "_data"


def test_harbor_is_found_next_to_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """uvx, uv tool and pipx put only defaultpick on PATH, not its dependencies' commands."""
    for name in ("python", "harbor"):
        (tmp_path / name).write_text("#!/bin/sh\n")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python"))
    monkeypatch.setenv("PATH", "/nonexistent")
    assert paths.harbor_command() == tmp_path / "harbor"
    (tmp_path / "harbor").unlink()
    assert paths.harbor_command() == Path("harbor")


# --- the CLI from any folder ------------------------------------------------------------------


@pytest.fixture
def elsewhere(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("ref", ["email/ts-next", "scenarios/email/ts-next", "email/ts-next/"])
def test_scenarios_are_found_by_id_from_any_folder(elsewhere: Path, ref: str) -> None:
    r = CliRunner().invoke(app, ["run", ref, "--trials", "2", "--budget-usd", "5", "--dry-run"])
    assert r.exit_code == 0, r.output
    assert "email/ts-next" in r.output


@pytest.mark.parametrize("ref", ["email/nope", "../email/ts-next", "email", "_shared/envfill"])
def test_unknown_scenarios_are_refused_with_a_pointer(elsewhere: Path, ref: str) -> None:
    r = CliRunner().invoke(app, ["plan", ref])
    assert r.exit_code == 2
    assert "defaultpick scenarios" in " ".join(unstyle(r.output).replace("│", " ").split())


def test_scenarios_lists_every_id(elsewhere: Path) -> None:
    r = CliRunner().invoke(app, ["scenarios"])
    want = sorted(
        p.parent.relative_to(ROOT / "scenarios").as_posix()
        for p in (ROOT / "scenarios").glob("*/*/scenario.yaml")
    )
    assert r.exit_code == 0
    assert r.output.split() == want


def test_recorded_runs_are_found_by_name(elsewhere: Path) -> None:
    r = CliRunner().invoke(
        app, ["report", "golden/m7/discovery-claude-code", "--format", "markdown"]
    )
    assert r.exit_code == 0, r.output
    assert "email" in r.output


# --- what is in the wheel -----------------------------------------------------------------------


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> zipfile.ZipFile:
    out = tmp_path_factory.mktemp("dist")
    # Like a release: the wheel is built from the source archive, not from the working tree.
    p = subprocess.run(
        ["uv", "build", "-q", "-o", str(out), str(ROOT)], capture_output=True, text=True
    )
    assert p.returncode == 0, p.stderr
    return zipfile.ZipFile(next(out.glob("*.whl")))


def test_wheel_holds_exactly_the_tracked_data(wheel: zipfile.ZipFile) -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "--", *BUNDLED, "traces/golden"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    results = [f for f in tracked if f.startswith("traces/") and f.endswith("/results.jsonl")]
    want = {f for f in tracked if not f.startswith("traces/")} | set(results)
    want |= {p.relative_to(ROOT).as_posix() for p in ROOT.glob("fixtures/*/.gitignore")}
    prefix = "defaultpick/_data/"
    have = {n.removeprefix(prefix) for n in wheel.namelist() if n.startswith(prefix)}
    have = {n for n in have if n and not n.endswith("/")}
    assert results
    assert have == want


def test_wheel_keeps_scripts_executable(wheel: zipfile.ZipFile) -> None:
    for info in wheel.infolist():
        rel = info.filename.removeprefix("defaultpick/_data/")
        if rel != info.filename and rel.endswith(".sh"):
            on_disk = (ROOT / rel).stat().st_mode & 0o111
            assert bool(info.external_attr >> 16 & 0o111) == bool(on_disk), rel


def test_wheel_description_has_no_relative_links(wheel: zipfile.ZipFile) -> None:
    """PyPI shows the README, where links into the repo must be absolute."""
    import re

    meta = next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))
    text = wheel.read(meta).decode()
    assert "Description-Content-Type: text/markdown" in text
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert links
    assert [x for x in links if not x.startswith("https://")] == []
