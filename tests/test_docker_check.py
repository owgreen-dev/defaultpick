"""Commands that start containers say so when Docker is off, before doing any work."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click import unstyle
from typer.testing import CliRunner

from defaultpick import cli
from defaultpick.docker import docker_problem

ROOT = Path(__file__).resolve().parent.parent
FLAGS = str(ROOT / "scenarios" / "feature-flags" / "py-fastapi")
DOWN = "Cannot connect to the Docker daemon at unix:///x/docker.sock. Is the docker daemon running?"
DENIED = "permission denied while trying to connect to the Docker daemon socket"


def _docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str | None) -> None:
    """Make PATH hold only a fake `docker` (or none at all)."""
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    if body is not None:
        exe = bindir / "docker"
        exe.write_text(f"#!/bin/sh\n{body}\n")
        exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(bindir))


def test_working_docker_is_no_problem(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _docker(tmp_path, monkeypatch, "echo 29.1.0")
    assert docker_problem() is None


@pytest.mark.parametrize(
    ("body", "says"),
    [
        (None, "not installed"),
        (f"echo '{DOWN}' >&2; exit 1", "isn't running"),
        ("exit 1", "isn't running"),
        ("echo ''", "isn't running"),  # a client answer without a server version
        (f"echo '{DENIED}' >&2; exit 1", "permission"),
    ],
)
def test_each_problem_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str | None, says: str
) -> None:
    _docker(tmp_path, monkeypatch, body)
    msg = docker_problem()
    assert msg is not None and says in msg
    assert "Docker" in msg


def test_docker_that_hangs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _docker(tmp_path, monkeypatch, "exec /bin/sleep 30")
    msg = docker_problem(timeout_s=0.3)
    assert msg is not None and "not responding" in msg


@pytest.fixture
def docker_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "docker_problem", lambda: "Docker isn't running.")

    def never(*_a: object, **_k: object) -> None:
        raise AssertionError("started work without Docker")

    for name in ("run_matrix", "regrade_run", "run_checks"):
        monkeypatch.setattr(cli, name, never)


@pytest.mark.usefixtures("docker_off")
def test_run_stops_before_any_work(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    args = ["run", FLAGS, "--agents", "oracle", "--trials", "1", "--runs-dir", str(runs)]
    r = CliRunner().invoke(cli.app, args)
    assert r.exit_code == 2
    assert "Docker isn't running." in unstyle(r.output)
    assert not runs.exists()


@pytest.mark.usefixtures("docker_off")
def test_check_library_stops_and_keeps_its_record(tmp_path: Path) -> None:
    record = tmp_path / "r.jsonl"
    r = CliRunner().invoke(cli.app, ["check-library", FLAGS, "--record", str(record)])
    assert r.exit_code == 2
    assert "Docker isn't running." in unstyle(r.output)
    assert not record.exists()


@pytest.mark.usefixtures("docker_off")
def test_regrade_stops(tmp_path: Path) -> None:
    golden = ROOT / "traces" / "golden" / "m7" / "discovery-claude-code"
    run_dir = tmp_path / "r1"
    run_dir.mkdir()
    found = next(golden.rglob("manifest.json"), None)
    assert found is not None
    (run_dir / "manifest.json").write_text(json.dumps(json.loads(found.read_text())))
    r = CliRunner().invoke(cli.app, ["regrade", "r1", "--runs-dir", str(tmp_path)])
    assert r.exit_code == 2
    assert "Docker isn't running." in unstyle(r.output)


@pytest.mark.usefixtures("docker_off")
def test_dry_run_needs_no_docker() -> None:
    r = CliRunner().invoke(cli.app, ["run", FLAGS, "--agents", "oracle", "--dry-run"])
    assert r.exit_code == 0, r.output


@pytest.mark.usefixtures("docker_off")
def test_argument_errors_come_first() -> None:
    r = CliRunner().invoke(cli.app, ["run", FLAGS, "--agents", "codex"])
    assert r.exit_code == 2
    assert "--budget-usd is required" in unstyle(r.output)


@pytest.mark.usefixtures("docker_off")
def test_check_library_accepts_ids_from_any_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    known = CliRunner().invoke(cli.app, ["check-library", "email/ts-next"])
    assert "Docker isn't running." in unstyle(known.output)  # got past finding the scenario
    unknown = CliRunner().invoke(cli.app, ["check-library", "email/nope"])
    assert unknown.exit_code == 2
    assert "defaultpick scenarios" in " ".join(unstyle(unknown.output).replace("│", " ").split())
