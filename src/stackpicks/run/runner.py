"""Runner: plan -> compile Harbor tasks -> `harbor run` per trial -> score -> results.jsonl.

M1 runs trials one at a time, so each trial's cost is the LiteLLM key's spend delta.
Run directory layout (runs/<run_id>/):
    manifest.json        RunManifest
    scenarios/<id>/      snapshot of each scenario.yaml used
    tasks/<trial_id>/    compiled Harbor task
    jobs/<job_name>/     Harbor output (one job per trial attempt)
    trials/<trial_id>.json   TrialRecord
    logs/<job_name>.log  harbor stdout/stderr
    results.jsonl        TrialResult rows, in run order
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import secrets
import shutil
import subprocess
from collections.abc import Callable, Mapping
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from stackpicks import __version__
from stackpicks.budget import VENDOR_KEYS, Proxy, settled_spend
from stackpicks.detect import obj
from stackpicks.plan import PlannedTrial, expand
from stackpicks.run.score import AGENT_EXCEPTIONS, score_trial
from stackpicks.scenarios import compile_task
from stackpicks.schemas import (
    AgentSpec,
    RunManifest,
    Scenario,
    TrialRecord,
    TrialResult,
    load_scenario,
)

MAX_ATTEMPTS = 3  # first try + up to two retries for infra errors


@dataclass(frozen=True)
class AgentProfile:
    id: str
    harbor_agent: str
    model: str | None
    version: str | None
    base_path: str
    live: bool
    vendor_key: str | None
    claude_limits: bool  # --ak max_turns / max_budget_usd (Claude Code only)


# Flags and versions from docs/harbor-notes.md (M0). Codex and OpenCode arrive in M4.
AGENTS: dict[str, AgentProfile] = {
    "claude-code": AgentProfile(
        "claude-code",
        "claude-code",
        "anthropic/claude-opus-5-5",
        "2.1.353",
        "",
        True,
        "ANTHROPIC_API_KEY",
        True,
    ),
    "oracle": AgentProfile("oracle", "oracle", None, None, "", False, None, False),
    "nop": AgentProfile("nop", "nop", None, None, "", False, None, False),
}


def trial_allowed(remaining: float, costs: list[float], max_usd: float) -> bool:
    """Schedule the next trial only if it can't overrun the budget on expected cost."""
    expected = mean(costs) if costs else max_usd
    return remaining >= expected


def child_env(env: Mapping[str, str], vkey: str | None) -> dict[str, str]:
    """Environment for `harbor`: no vendor keys, telemetry off, the virtual key as SP_VKEY."""
    out = {k: v for k, v in env.items() if k not in VENDOR_KEYS and not k.startswith("LITELLM_")}
    out.pop("SP_VKEY", None)
    out["HARBOR_TELEMETRY"] = "off"
    out["PYTHONWARNINGS"] = "ignore"
    out["COLUMNS"] = "200"
    if vkey:
        out["SP_VKEY"] = vkey
    return out


def _num(x: float) -> str:
    return f"{round(x, 2):g}"


def build_harbor_cmd(
    harbor_bin: Path,
    task_dir: Path,
    jobs_dir: Path,
    job_name: str,
    profile: AgentProfile,
    scenario: Scenario,
    max_usd: float,
    base_url: str | None,
    model: str | None,
) -> list[str]:
    cmd = [
        str(harbor_bin),
        "run",
        "-p",
        str(task_dir),
        "-e",
        "docker",
        "-n",
        "1",
        "-a",
        profile.harbor_agent,
        "-o",
        str(jobs_dir),
        "--job-name",
        job_name,
        "-y",
    ]
    if not profile.live:
        return cmd
    cmd += ["-m", model or profile.model or ""]
    if profile.version:
        cmd += ["--ak", f"version={profile.version}"]
    if profile.claude_limits:
        cmd += ["--ak", f"max_turns={scenario.budget.max_turns}"]
        cmd += ["--ak", f"max_budget_usd={_num(max_usd)}"]
    if scenario.web:
        # A restricted agent network turns web search off unless asked (harbor-notes gotcha 1).
        cmd += ["--ak", "disable_web_search=false"]
    cmd += ["--base-url", f"{base_url}{profile.base_path}", "--api-key-name", "SP_VKEY"]
    cmd += ["--atif-version", "1", "--atif-version", "2", "--atif-allow-major-conversion"]
    return cmd


def new_run_id() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ") + "-" + secrets.token_hex(2)


def _git_sha(repo_root: Path) -> str:
    try:
        sha = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _docker_version() -> str:
    try:
        r = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return r.stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def _inputs_digest(repo_root: Path, scenario: Scenario) -> str:
    """Hash of what the sandbox image is built from (Dockerfile + fixture files)."""
    h = hashlib.sha256()
    files = [repo_root / "images" / scenario.stack / "Dockerfile"]
    fixture = repo_root / scenario.fixture
    files += sorted(p for p in fixture.rglob("*") if p.is_file() and "node_modules" not in p.parts)
    for f in files:
        h.update(f.relative_to(repo_root).as_posix().encode())
        h.update(f.read_bytes())
    return "inputs-sha256:" + h.hexdigest()


def _harbor_version() -> str:
    try:
        return importlib.metadata.version("harbor")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _find_trial_dir(job_dir: Path) -> Path | None:
    hits = sorted(p.parent for p in job_dir.glob("*/result.json"))
    return hits[0] if hits else None


def _is_infra(trial_dir: Path | None) -> bool:
    if trial_dir is None:
        return True
    result = obj(json.loads((trial_dir / "result.json").read_text()))
    exc = obj(result.get("exception_info")).get("exception_type")
    return isinstance(exc, str) and exc not in AGENT_EXCEPTIONS


def _write_json(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")


def run(
    scenario_dirs: list[Path],
    agents: list[str],
    trials: int,
    budget_usd: float | None,
    seed: int,
    runs_dir: Path,
    repo_root: Path,
    *,
    model: str | None = None,
    solution: str | None = None,
    harbor_bin: Path | None = None,
    env: Mapping[str, str] | None = None,
    proxy_factory: Callable[[str], Any] | None = None,
    settle_s: float = 3.0,
    echo: Callable[[str], None] = lambda _msg: None,
) -> Path:
    """Run the matrix and return the run directory."""
    env = dict(os.environ if env is None else env)
    unknown = [a for a in agents if a not in AGENTS]
    if unknown:
        raise ValueError(f"unknown agent(s) {unknown}; M1 supports {sorted(AGENTS)}")
    profiles = {a: AGENTS[a] for a in agents}
    live = [p for p in profiles.values() if p.live]
    if live and budget_usd is None:
        raise ValueError("--budget-usd is required when running a live agent")
    for p in live:
        if p.vendor_key and not env.get(p.vendor_key):
            raise ValueError(
                f"{p.vendor_key} must be set in the environment (it goes only to the proxy)"
            )
    harbor = harbor_bin or Path(shutil.which("harbor") or "harbor")
    scenarios = [load_scenario(Path(d)) for d in scenario_dirs]
    by_id = {s.id: s for s in scenarios}
    plan = expand(scenarios, agents, trials, seed)

    run_id = new_run_id()
    run_dir = Path(runs_dir) / run_id
    for sub in ("tasks", "jobs", "trials", "logs"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    for s in scenarios:
        snap = run_dir / "scenarios" / s.id / "scenario.yaml"
        snap.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s.root / "scenario.yaml", snap)
    for t in plan:
        s = by_id[t.scenario_id]
        ref = solution or (s.reference_solutions[0] if s.reference_solutions else None)
        compile_task(
            s,
            t,
            run_dir / "tasks",
            repo_root=repo_root,
            solution=ref if t.agent == "oracle" else None,
        )

    alias = f"run-{run_id}" if live else None
    manifest = RunManifest(
        run_id=run_id,
        stackpicks_version=__version__,
        harbor_version=_harbor_version(),
        git_sha=_git_sha(repo_root),
        agents=[
            AgentSpec(
                id=p.id,
                harbor_agent=p.harbor_agent,
                agent_version=p.version or "builtin",
                model=(model or p.model or "none") if p.live else "none",
            )
            for p in profiles.values()
        ],
        scenarios=[s.id for s in scenarios],
        trials_per_cell=trials,
        sampling_seed=seed,
        images={s.stack: _inputs_digest(repo_root, s) for s in scenarios},
        budget_usd=budget_usd,
        litellm_key_alias=alias,
        host={"os": platform.platform(), "docker": _docker_version()},
    )
    _write_json(run_dir / "manifest.json", manifest.model_dump_json(indent=2))

    def default_factory(project: str) -> Proxy:
        return Proxy(project, env=env)

    factory: Callable[[str], Any] = proxy_factory or default_factory

    with ExitStack() as stack:
        proxy: Any = None
        vkey: str | None = None
        if live:
            assert budget_usd is not None and alias is not None
            echo(f"starting LiteLLM proxy, key {alias} with max_budget ${budget_usd:g}")
            proxy = stack.enter_context(factory("stackpicks-" + run_id.lower()[-4:]))
            vkey = proxy.mint_key(alias, budget_usd)
        costs: list[float] = []
        results_file = run_dir / "results.jsonl"
        for n, t in enumerate(plan, 1):
            record = _run_one(
                t,
                by_id[t.scenario_id],
                profiles[t.agent],
                run_dir,
                harbor,
                env,
                proxy,
                vkey,
                budget_usd,
                costs,
                model,
                settle_s,
                echo,
                n,
                len(plan),
            )
            _write_json(run_dir / "trials" / f"{t.trial_id}.json", record.model_dump_json(indent=2))
            row = score_trial(record, run_dir, by_id[t.scenario_id], repo_root)
            with results_file.open("a") as fh:
                fh.write(row.model_dump_json() + "\n")
            echo(
                f"  -> {row.outcome}, picked={row.picked}, "
                f"tests_passed={row.tests_passed}, ${row.usd:.4f}"
            )
    return run_dir


def _run_one(
    t: PlannedTrial,
    scenario: Scenario,
    profile: AgentProfile,
    run_dir: Path,
    harbor: Path,
    env: Mapping[str, str],
    proxy: Any,
    vkey: str | None,
    budget_usd: float | None,
    costs: list[float],
    model: str | None,
    settle_s: float,
    echo: Callable[[str], None],
    n: int,
    total: int,
) -> TrialRecord:
    base: dict[str, Any] = {
        "trial_id": t.trial_id,
        "run_id": run_dir.name,
        "scenario_id": t.scenario_id,
        "prompt_id": t.prompt_id,
        "persona": t.persona,
        "agent": t.agent,
        "harbor_agent": profile.harbor_agent,
        "model": (model or profile.model) if profile.live else None,
        "agent_version": profile.version,
        "web": scenario.web,
    }
    cap = scenario.budget.max_usd
    before = 0.0
    if profile.live and proxy is not None and vkey is not None and budget_usd is not None:
        before = proxy.key_spend(vkey)
        remaining = budget_usd - before
        if not trial_allowed(remaining, costs, scenario.budget.max_usd):
            echo(f"[{n}/{total}] {t.trial_id}: skipped (${remaining:.2f} left)")
            return TrialRecord(
                **base, harbor_trial_dir=None, usd=None, attempts=0, status="skipped"
            )
        cap = min(scenario.budget.max_usd, remaining)
    trial_dir: Path | None = None
    attempts = 0
    for attempts in range(1, MAX_ATTEMPTS + 1):
        job_name = f"{t.trial_id}-a{attempts}"
        echo(f"[{n}/{total}] {t.trial_id} ({t.prompt_id}/{t.persona}) attempt {attempts}")
        cmd = build_harbor_cmd(
            harbor,
            run_dir / "tasks" / t.trial_id,
            run_dir / "jobs",
            job_name,
            profile,
            scenario,
            cap,
            getattr(proxy, "base_url", None),
            model,
        )
        with (run_dir / "logs" / f"{job_name}.log").open("w") as log:
            subprocess.run(
                cmd,
                env=child_env(env, vkey),
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=4 * 3600,
            )
        trial_dir = _find_trial_dir(run_dir / "jobs" / job_name)
        if not _is_infra(trial_dir):
            break
        echo(f"  infra error on attempt {attempts}")
    usd: float | None = None
    if profile.live and proxy is not None and vkey is not None:
        after = (
            settled_spend(proxy, vkey, wait_s=settle_s) if settle_s > 0 else proxy.key_spend(vkey)
        )
        usd = round(after - before, 6)
        costs.append(usd)
    status = "infra_error" if _is_infra(trial_dir) else "done"
    rel = trial_dir.relative_to(run_dir).as_posix() if trial_dir else None
    return TrialRecord(**base, harbor_trial_dir=rel, usd=usd, attempts=attempts, status=status)


def _read_rows(path: Path) -> list[TrialResult]:
    if not path.is_file():
        return []
    return [TrialResult.model_validate_json(x) for x in path.read_text().splitlines() if x.strip()]


def rescore(
    run_dir: Path,
    repo_root: Path,
    *,
    regrade: bool = False,
    harbor_bin: Path | None = None,
    echo: Callable[[str], None] = lambda _msg: None,
) -> tuple[list[TrialResult], int]:
    """Recompute results from saved artifacts; never runs an agent.

    With regrade=True, `harbor job regrade` first re-runs each trial's hidden tests on the
    saved workspace (Docker, no model calls). Writes results.rescored.jsonl and returns
    (rows, number of rows that differ from results.jsonl).
    """
    run_dir = Path(run_dir)
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    scenarios = {sid: load_scenario(repo_root / "scenarios" / sid) for sid in manifest.scenarios}
    old = _read_rows(run_dir / "results.jsonl")
    order = {r.trial_id: i for i, r in enumerate(old)}
    records = [
        TrialRecord.model_validate_json(p.read_text()) for p in (run_dir / "trials").glob("*.json")
    ]
    records.sort(key=lambda r: (order.get(r.trial_id, len(order)), r.trial_id))
    harbor = harbor_bin or Path(shutil.which("harbor") or "harbor")
    rows: list[TrialResult] = []
    for rec in records:
        verifier_dir = (
            _regrade(rec, run_dir, harbor, echo) if regrade and rec.harbor_trial_dir else None
        )
        rows.append(
            score_trial(
                rec, run_dir, scenarios[rec.scenario_id], repo_root, verifier_dir=verifier_dir
            )
        )
    (run_dir / "results.rescored.jsonl").write_text(
        "".join(r.model_dump_json() + "\n" for r in rows)
    )
    old_by_id = {r.trial_id: r for r in old}
    mismatches = sum(1 for r in rows if old_by_id.get(r.trial_id) != r)
    mismatches += sum(1 for tid in old_by_id if tid not in {r.trial_id for r in rows})
    return rows, mismatches


def _regrade(rec: TrialRecord, run_dir: Path, harbor: Path, echo: Callable[[str], None]) -> Path:
    """Re-run the hidden tests on the saved workspace; return the new trial directory."""
    assert rec.harbor_trial_dir is not None
    job_dir = (run_dir / rec.harbor_trial_dir).parent
    name = f"{job_dir.name}-regrade-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}"
    echo(f"regrading {rec.trial_id} -> jobs/{name}")
    cmd = [
        str(harbor),
        "job",
        "regrade",
        str(job_dir),
        "-p",
        str(run_dir / "tasks" / rec.trial_id),
        "--job-name",
        name,
        "-o",
        str(run_dir / "jobs"),
        "-n",
        "1",
    ]
    with (run_dir / "logs" / f"{name}.log").open("w") as log:
        subprocess.run(
            cmd,
            env=child_env(os.environ, None),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=3600,
        )
    new_dir = _find_trial_dir(run_dir / "jobs" / name)
    if new_dir is None:
        raise RuntimeError(
            f"harbor job regrade produced no trial for {rec.trial_id}; see logs/{name}.log"
        )
    return new_dir


__all__ = [
    "AGENTS",
    "AgentProfile",
    "build_harbor_cmd",
    "child_env",
    "new_run_id",
    "rescore",
    "run",
    "trial_allowed",
]
