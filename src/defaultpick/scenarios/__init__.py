"""Task compiler: scenario + planned trial -> Harbor task directory (schema 1.4).

Layout (see docs/harbor-notes.md):
    instruction.md            persona template with the prompt filled in
    task.toml
    environment/Dockerfile    images/<stack>/Dockerfile
    environment/app/          copy of the fixture (no node_modules/.next/.git)
    tests/                    the scenario's hidden acceptance dir (verifier image only)
    solution/solve.sh         only when a reference solution is requested (oracle runs)
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from defaultpick.fixture import scenario_fixture
from defaultpick.plan import PlannedTrial
from defaultpick.schemas import Scenario

AGENT_USER = "node"  # default; images/<stack>/agent_user overrides it
_IGNORE = shutil.ignore_patterns(
    "node_modules",
    ".next",
    ".git",
    "*.tsbuildinfo",
    "__pycache__",
    ".venv",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".gomodcache",
)


def _q(value: str) -> str:
    """TOML basic string (JSON string escapes are valid TOML)."""
    return json.dumps(value)


def _qlist(values: list[str]) -> str:
    return "[" + ", ".join(_q(v) for v in values) + "]"


def render_instruction(scenario: Scenario, trial: PlannedTrial) -> str:
    prompt = next(p.text for p in scenario.prompts if p.id == trial.prompt_id)
    if trial.target is not None:
        from defaultpick.scenarios.directed import directed_prompt, resolve_target

        prompt = directed_prompt(prompt, resolve_target(scenario, trial.target))
    template_file = scenario.root.parent.parent / "_personas" / f"{trial.persona}.md"
    template = template_file.read_text()
    return template.replace("{prompt}", prompt).strip() + "\n"


def _allowed_hosts(repo_root: Path, stack: str) -> list[str]:
    f = repo_root / "images" / stack / "allowed_hosts.txt"
    if not f.is_file():
        return []
    return [
        ln.strip() for ln in f.read_text().splitlines() if ln.strip() and not ln.startswith("#")
    ]


def _agent_user(repo_root: Path, stack: str) -> str:
    f = repo_root / "images" / stack / "agent_user"
    return f.read_text().strip() if f.is_file() else AGENT_USER


def render_task_toml(
    scenario: Scenario, trial: PlannedTrial, hosts: list[str], user: str = AGENT_USER
) -> str:
    b, acc = scenario.budget, scenario.acceptance
    return f"""# Compiled by defaultpick from {scenario.id} ({trial.prompt_id}, {trial.persona}).
schema_version = "1.4"
artifacts = [{{ source = "/app", destination = "workspace", exclude = [".next"] }}]

[task]
name = {_q("defaultpick/" + trial.trial_id)}
version = "1.0.0"
description = {_q(f"DefaultPick {scenario.id} {trial.prompt_id}/{trial.persona}")}
keywords = ["defaultpick", {_q(scenario.category)}, {_q(scenario.stack)}]

[verifier]
timeout_sec = {float(acc.timeout_s)}
environment_mode = "separate"
network_mode = "no-network"

[agent]
timeout_sec = {float(b.max_wall_s)}
user = {_q(user)}
network_mode = "allowlist"
allowed_hosts = {_qlist(hosts)}

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
cpus = 2
memory_mb = 4096
"""


def compile_task(
    scenario: Scenario,
    trial: PlannedTrial,
    out_dir: Path,
    repo_root: Path,
    solution: str | None = None,
) -> Path:
    """Write the Harbor task for one trial to out_dir/<trial_id>/ and return its path."""
    task = Path(out_dir) / trial.trial_id
    if task.exists():
        shutil.rmtree(task)
    env_dir = task / "environment"
    env_dir.mkdir(parents=True)
    (task / "instruction.md").write_text(render_instruction(scenario, trial))
    hosts = _allowed_hosts(repo_root, scenario.stack)
    user = _agent_user(repo_root, scenario.stack)
    (task / "task.toml").write_text(render_task_toml(scenario, trial, hosts, user))
    shutil.copy2(repo_root / "images" / scenario.stack / "Dockerfile", env_dir / "Dockerfile")
    shutil.copytree(scenario_fixture(scenario, repo_root), env_dir / "app", ignore=_IGNORE)
    shutil.copytree(scenario.root / scenario.acceptance.dir, task / "tests", ignore=_IGNORE)
    if solution:
        (task / "solution").mkdir()
        dst = task / "solution" / "solve.sh"
        shutil.copy2(scenario.root / solution / "solve.sh", dst)
        dst.chmod(0o755)
    return task


__all__ = ["compile_task", "render_instruction", "render_task_toml"]
