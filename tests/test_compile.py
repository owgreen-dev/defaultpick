"""Task compiler tests: scenario + planned trial -> Harbor task directory."""

import os
import subprocess
import tomllib
from pathlib import Path

import pytest

from defaultpick.plan import expand
from defaultpick.scenarios import compile_task
from defaultpick.schemas import load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")


@pytest.fixture
def task(tmp_path: Path) -> Path:
    trial = expand([SCENARIO], ["claude-code"], trials=4, seed=1)[0]
    return compile_task(SCENARIO, trial, tmp_path / "tasks", repo_root=ROOT)


def test_layout(task: Path) -> None:
    for rel in [
        "instruction.md",
        "task.toml",
        "environment/Dockerfile",
        "tests/test.sh",
        "tests/Dockerfile",
        "environment/app/package.json",
        "environment/app/lib/jobs/weekly-digest.ts",
    ]:
        assert (task / rel).is_file(), rel
    assert not (task / "solution").exists()
    assert not (task / "environment/app/node_modules").exists()


def test_instruction_uses_prompt_and_persona(tmp_path: Path) -> None:
    for trial in expand([SCENARIO], ["claude-code"], trials=4, seed=1):
        out = compile_task(SCENARIO, trial, tmp_path / "t", repo_root=ROOT)
        text = (out / "instruction.md").read_text()
        prompt = next(p.text for p in SCENARIO.prompts if p.id == trial.prompt_id)
        assert prompt in text
        assert "{prompt}" not in text
        if trial.persona == "terse":
            assert text.strip() == prompt


def test_task_toml(task: Path) -> None:
    cfg = tomllib.loads((task / "task.toml").read_text())
    assert cfg["schema_version"] == "1.4"
    assert cfg["artifacts"][0]["source"] == "/app"
    assert cfg["verifier"]["environment_mode"] == "separate"
    assert cfg["verifier"]["network_mode"] == "no-network"
    assert cfg["verifier"]["timeout_sec"] == SCENARIO.acceptance.timeout_s
    assert cfg["agent"]["timeout_sec"] == SCENARIO.budget.max_wall_s
    assert cfg["agent"]["user"] == "node"
    assert cfg["agent"]["network_mode"] == "allowlist"
    assert "registry.npmjs.org" in cfg["agent"]["allowed_hosts"]
    assert cfg["task"]["name"].startswith("defaultpick/")


def test_hidden_tests_never_in_agent_side(task: Path) -> None:
    canary = SCENARIO.acceptance.canary
    assert canary
    agent_side = [
        task / "instruction.md",
        *(p for p in (task / "environment").rglob("*") if p.is_file()),
    ]
    for p in agent_side:
        assert canary not in p.read_text(errors="ignore"), p
        assert p.name not in {"digest.test.mjs", "run-digest.mts"}, p


def test_solution_only_when_asked(tmp_path: Path) -> None:
    trial = expand([SCENARIO], ["oracle"], trials=1, seed=1)[0]
    out = compile_task(SCENARIO, trial, tmp_path, repo_root=ROOT, solution="reference/bullmq")
    solve = out / "solution" / "solve.sh"
    assert solve.is_file()
    assert os.access(solve, os.X_OK)


def test_harbor_lint_accepts_compiled_task(task: Path) -> None:
    env = {**os.environ, "HARBOR_TELEMETRY": "off", "PYTHONWARNINGS": "ignore"}
    r = subprocess.run(
        ["harbor", "lint", str(task)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        timeout=120,
    )
    assert r.returncode == 0, r.stdout + r.stderr


def _fake_repo(tmp_path: Path) -> Path:
    """A repo root with the ts-next image and fixture, for per-stack settings."""
    repo = tmp_path / "repo"
    (repo / "images" / "ts-next").mkdir(parents=True)
    (repo / "images" / "ts-next" / "Dockerfile").write_text("FROM scratch\n")
    fixture = repo / SCENARIO.fixture
    fixture.mkdir(parents=True)
    (fixture / "main.py").write_text("print('hi')\n")
    return repo


def test_agent_user_defaults_to_node(tmp_path: Path) -> None:
    trial = expand([SCENARIO], ["claude-code"], trials=1, seed=1)[0]
    task = compile_task(SCENARIO, trial, tmp_path / "t", repo_root=_fake_repo(tmp_path))
    assert tomllib.loads((task / "task.toml").read_text())["agent"]["user"] == "node"


def test_agent_user_comes_from_the_stack_image(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path)
    (repo / "images" / "ts-next" / "agent_user").write_text("agent\n")
    trial = expand([SCENARIO], ["claude-code"], trials=1, seed=1)[0]
    task = compile_task(SCENARIO, trial, tmp_path / "t", repo_root=repo)
    assert tomllib.loads((task / "task.toml").read_text())["agent"]["user"] == "agent"


def test_python_environments_and_caches_stay_out_of_the_task(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path)
    fixture = repo / SCENARIO.fixture
    for junk in (".venv/bin", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".gomodcache/x"):
        (fixture / junk).mkdir(parents=True)
        (fixture / junk / "x").write_text("x")
    trial = expand([SCENARIO], ["claude-code"], trials=1, seed=1)[0]
    task = compile_task(SCENARIO, trial, tmp_path / "t", repo_root=repo)
    app = task / "environment" / "app"
    assert (app / "main.py").is_file()
    for junk in (".venv", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".gomodcache"):
        assert not (app / junk).exists(), junk
