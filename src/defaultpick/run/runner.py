"""Runner: plan -> compile Harbor tasks -> `harbor run` per trial -> score -> results.jsonl.

Each trial is its own `harbor run` subprocess; up to `concurrency` run at once. A live run
gets one LiteLLM team whose max_budget is the run's hard cap, and each trial gets its own
key in that team, so a trial's cost is its key's spend (docs/decisions/0008).
Run directory layout (runs/<run_id>/):
    manifest.json        RunManifest
    scenarios/<id>/      snapshot of each scenario.yaml used
    tasks/<trial_id>/    compiled Harbor task
    jobs/<job_name>/     Harbor output (one job per trial attempt)
    trials/<trial_id>.json   TrialRecord
    logs/<job_name>.log  harbor stdout/stderr
    results.jsonl        TrialResult rows, in the order trials finished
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
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

from defaultpick import __version__
from defaultpick.budget import VENDOR_KEYS, Proxy, proxy_model_name, settled_spend
from defaultpick.fixture import scenario_fixture
from defaultpick.paths import harbor_command
from defaultpick.plan import PlannedTrial, estimate_cost, expand, load_history
from defaultpick.run.score import (
    ARTIFACT_COPY_FAILED,
    PROVIDER_REFUSED,
    infra_exception,
    score_trial,
    stored_regrade,
)
from defaultpick.scenarios import compile_task
from defaultpick.scenarios.directed import resolve_target
from defaultpick.schemas import (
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
    npm_package: str | None = None  # pre-installed in images/<stack>/Dockerfile at `version`
    native_config: str | None = None  # the agent's own settings as JSON, for `--ak <arg>=`
    config_arg: str = "config"  # Harbor's name for that argument


# Codex's built-in `openai` provider streams over a Responses WebSocket, which stalled
# silently until the agent timeout in 4 of 12 M4 trials. A custom provider with
# WebSockets off streams over SSE, which has an idle timeout (300 s) and retries (5).
# Harbor fills base_url from --base-url and the key from --api-key-name into env_key.
# Keys from the Codex config reference; `openai` is a reserved id (harbor-notes gotcha 14).
# The display name must be "OpenAI": with any other name Codex hides its web search tool
# (harbor-notes gotcha 19). Study 001 ran without it.
CODEX_CONFIG = json.dumps(
    {
        "model_provider": "litellm",
        "model_providers": {
            "litellm": {
                "name": "OpenAI",
                "env_key": "OPENAI_API_KEY",
                "wire_api": "responses",
                "supports_websockets": False,
            }
        },
    },
    separators=(",", ":"),
)


# Flags, versions and models from docs/harbor-notes.md (M0); the images pre-install these
# versions so Harbor skips its own install.
AGENTS: dict[str, AgentProfile] = {
    "claude-code": AgentProfile(
        "claude-code",
        "claude-code",
        "anthropic/claude-opus-5-5",
        "2.1.358",
        "",
        True,
        "ANTHROPIC_API_KEY",
        True,
        "@anthropic-ai/claude-code",
    ),
    "codex": AgentProfile(
        "codex",
        "codex",
        "openai/gpt-6.3-astra",
        "0.179.0",
        "/v1",
        True,
        "OPENAI_API_KEY",
        False,
        "@openai/codex",
        CODEX_CONFIG,
    ),
    "opencode": AgentProfile(
        "opencode",
        "opencode-v2",
        "anthropic/claude-opus-5-5",
        "2.7.0",
        "/v1",
        True,
        "ANTHROPIC_API_KEY",
        False,
        "@opencode/cli",
        # Its web search asks the user to allow it and choose a provider, which an unattended
        # run can't answer: the run then exits with an error (harbor-notes gotcha 23).
        json.dumps({"websearch": False}, separators=(",", ":")),
        "opencode_config",
    ),
    "oracle": AgentProfile("oracle", "oracle", None, None, "", False, None, False),
    "nop": AgentProfile("nop", "nop", None, None, "", False, None, False),
}


# Text LiteLLM puts in the error an agent sees when a key or team budget runs out.
BUDGET_MARKERS = ("budget_exceeded", "Budget has been exceeded")
PRUNE = (".gomodcache", ".venv", "node_modules")  # dependency dirs; scoring never reads them


def trial_allowed(remaining: float, costs: list[float], max_usd: float) -> bool:
    """Schedule the next trial only if it can't overrun the budget on expected cost.

    costs: this run's measured costs for the agent. max_usd: the expected cost when there are
    none yet (an estimate from earlier runs, or the scenario's max_usd)."""
    expected = mean(costs) if costs else max_usd
    return remaining >= expected


def docker_builder() -> str | None:
    """The current Docker context's built-in builder, or None if Docker can't say.

    `docker compose build` uses the globally selected buildx builder. A docker-container
    builder exports each 4.7 GB image as a tarball and loads it (about 80 s per trial in
    M4); the docker-driver builder, named after its context, writes straight into the
    image store (5 s warm). Harbor gets BUILDX_BUILDER; global settings are not touched.
    """
    try:
        r = subprocess.run(
            ["docker", "context", "show"], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    name = r.stdout.strip()
    return name if r.returncode == 0 and name else None


def child_env(
    env: Mapping[str, str], vkey: str | None, builder: str | None = None
) -> dict[str, str]:
    """Environment for `harbor`: no vendor keys, telemetry off, the virtual key as SP_VKEY."""
    out = {k: v for k, v in env.items() if k not in VENDOR_KEYS and not k.startswith("LITELLM_")}
    out.pop("SP_VKEY", None)
    out["HARBOR_TELEMETRY"] = "off"
    out["PYTHONWARNINGS"] = "ignore"
    out["COLUMNS"] = "200"
    if builder:
        out["BUILDX_BUILDER"] = builder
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
    if profile.native_config:
        cmd += ["--ak", f"{profile.config_arg}={profile.native_config}"]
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
    fixture = scenario_fixture(scenario, repo_root)
    files += sorted(p for p in fixture.rglob("*") if p.is_file() and "node_modules" not in p.parts)
    for f in files:
        rel = f.relative_to(fixture) if f.is_relative_to(fixture) else f.relative_to(repo_root)
        h.update(rel.as_posix().encode())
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
    return trial_dir is None or infra_exception(trial_dir) is not None


def _retryable(trial_dir: Path | None) -> bool:
    """Infra errors are retried, except a failed workspace copy (its cause is usually in
    the agent's own workspace, harbor-notes gotcha 18, so a retry pays for it again) and a
    provider refusal (spend limit or rejected key: every retry fails the same way)."""
    return _is_infra(trial_dir) and (
        trial_dir is None
        or infra_exception(trial_dir) not in (ARTIFACT_COPY_FAILED, *PROVIDER_REFUSED)
    )


def _default_reference(scenario: Scenario, target: str | None) -> str | None:
    """The oracle's solution: the reference named after the target, else the first one."""
    refs = scenario.reference_solutions
    if target is not None and f"reference/{target}" in refs:
        return f"reference/{target}"
    return refs[0] if refs else None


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
    concurrency: int = 1,
    history: list[TrialResult] | None = None,
    keep_workspaces: bool = False,
    target: str | None = None,
    resume: Path | None = None,
    raise_budget: bool = False,
) -> Path:
    """Run the matrix and return the run directory.

    target: directed mode (decision 0016). Every prompt names this candidate (its name or
    one of its packages); it must be a candidate of every scenario in the run.

    history: earlier result rows for expected costs (default: runs_dir and traces/golden).
    keep_workspaces: keep node_modules in saved workspaces (needed for a later --regrade).
    resume: an earlier run directory to finish. The matrix must match its manifest. Trials
    without a result row run, and so do those skipped or refused for a provider usage limit
    (the old rows are kept in logs/). The budget is cut by everything already spent.
    raise_budget: with resume, accept a budget_usd above the manifest's. It is still the
    run's total; the manifest keeps the original and logs/resume-N.txt records the change.
    """
    if raise_budget and resume is None:
        raise ValueError("--raise-budget only works with --resume")
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    env = dict(os.environ if env is None else env)
    builder = docker_builder()
    unknown = [a for a in agents if a not in AGENTS]
    if unknown:
        raise ValueError(f"unknown agent(s) {unknown}; supported: {sorted(AGENTS)}")
    profiles = {a: AGENTS[a] for a in agents}
    live = [p for p in profiles.values() if p.live]
    if live and budget_usd is None:
        raise ValueError("--budget-usd is required when running a live agent")
    for p in live:
        if p.vendor_key and not env.get(p.vendor_key):
            raise ValueError(
                f"{p.vendor_key} must be set in the environment (it goes only to the proxy)"
            )
    harbor = harbor_bin or harbor_command()
    scenarios = [load_scenario(Path(d)) for d in scenario_dirs]
    by_id = {s.id: s for s in scenarios}
    if target is not None:
        names = {resolve_target(s, target).name for s in scenarios}
        if len(names) != 1:
            raise ValueError(f"{target!r} names different candidates across scenarios: {names}")
        target = names.pop()
    plan = expand(scenarios, agents, trials, seed, target=target)
    models = {a: (model or p.model) if p.live else None for a, p in profiles.items()}
    if history is None:
        history = load_history([Path(runs_dir), repo_root / "traces" / "golden"])
    prior = {
        (c.scenario_id, c.agent): c.per_trial for c in estimate_cost(plan, by_id, history, models)
    }

    done_rows: list[TrialResult] = []
    budget_left = budget_usd
    if resume is not None:
        run_dir = Path(resume)
        run_id = run_dir.name
        old_rows, old_budget = _check_resume(
            run_dir, scenarios, agents, trials, seed, target, budget_usd, raise_budget
        )
        done_rows = [r for r in old_rows if not _never_ran(r)]
        done = {r.trial_id for r in done_rows}
        plan = [t for t in plan if t.trial_id not in done]
        spent = sum(r.usd for r in old_rows)
        if budget_usd is not None:
            budget_left = round(budget_usd - spent, 4)
        n_resume = len(list((run_dir / "logs").glob("resume-*.txt"))) + 1
        alias = f"run-{run_id}-resume{n_resume}" if live else None
        if len(done_rows) < len(old_rows):  # those trials get new rows; keep the old file
            results = run_dir / "results.jsonl"
            shutil.copy2(results, run_dir / "logs" / f"results-before-resume-{n_resume}.jsonl")
            tmp = results.with_suffix(".tmp")
            tmp.write_text("".join(r.model_dump_json() + "\n" for r in done_rows))
            tmp.replace(results)
        raised = (
            f"budget raised from ${old_budget:g} to ${budget_usd:g}\n"
            if old_budget is not None and budget_usd is not None and budget_usd > old_budget
            else ""
        )
        (run_dir / "logs" / f"resume-{n_resume}.txt").write_text(
            f"resumed at {datetime.now(UTC).isoformat()}: {len(done)} trials kept "
            f"(${spent:.2f}), {len(plan)} to run, budget left ${budget_left}\n{raised}"
        )
        echo(f"resuming {run_id}: {len(done)} trials kept, {len(plan)} to run")
    else:
        run_id = new_run_id()
        run_dir = Path(runs_dir) / run_id
        for sub in ("tasks", "jobs", "trials", "logs"):
            (run_dir / sub).mkdir(parents=True, exist_ok=True)
        for s in scenarios:
            snap = run_dir / "scenarios" / s.id / "scenario.yaml"
            snap.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s.root / "scenario.yaml", snap)
        alias = f"run-{run_id}" if live else None
    for t in plan:
        if (run_dir / "tasks" / t.trial_id).exists():
            continue  # compiled when the run started (resume)
        s = by_id[t.scenario_id]
        ref = solution or _default_reference(s, target)
        compile_task(
            s,
            t,
            run_dir / "tasks",
            repo_root=repo_root,
            solution=ref if t.agent == "oracle" else None,
        )
    if resume is None:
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
            concurrency=concurrency,
            target=target,
        )
        _write_json(run_dir / "manifest.json", manifest.model_dump_json(indent=2))

    def default_factory(project: str) -> Proxy:
        return Proxy(project, env=env, log_path=run_dir / "logs" / "litellm.log")

    factory: Callable[[str], Any] = proxy_factory or default_factory

    with ExitStack() as stack:
        proxy: Any = None
        team: str | None = None
        if live:
            assert budget_left is not None and alias is not None
            echo(f"starting LiteLLM proxy, team {alias} with max_budget ${budget_left:g}")
            proxy = stack.enter_context(factory("defaultpick-" + run_id.lower()[-4:]))
            used = sorted({proxy_model_name(models[p.id] or "") for p in live})
            missing = proxy.unpriced(used)
            if missing:
                raise ValueError(
                    f"model(s) {missing} have no price in the LiteLLM proxy: spend would be "
                    "recorded as $0 and the budget would never trip. Add prices to "
                    "infra/litellm/config.yaml."
                )
            team = proxy.create_team(alias, budget_left)
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=concurrency))
        costs: dict[str, list[float]] = {a: [] for a in agents}
        for r in done_rows:  # a resumed run's kept trials inform expected costs
            if r.outcome != "skipped":
                costs[r.agent].append(r.usd)
        inflight: dict[Future[TrialRecord], tuple[PlannedTrial, float]] = {}
        results_file = run_dir / "results.jsonl"
        stopped = False
        limited: set[str] = set()  # vendor keys whose provider refused for a usage limit

        def finish(rec: TrialRecord) -> None:
            scenario = by_id[rec.scenario_id]
            row = score_trial(rec, run_dir, scenario, repo_root)
            if rec.harbor_trial_dir and not keep_workspaces:
                rec = rec.model_copy(
                    update={"pruned": prune_workspace(run_dir / rec.harbor_trial_dir)}
                )
            _write_json(run_dir / "trials" / f"{rec.trial_id}.json", rec.model_dump_json(indent=2))
            with results_file.open("a") as fh:
                fh.write(row.model_dump_json() + "\n")
            trial_dir = run_dir / rec.harbor_trial_dir if rec.harbor_trial_dir else None
            vendor = profiles[rec.agent].vendor_key
            if vendor and trial_dir and infra_exception(trial_dir) in PROVIDER_REFUSED:
                if vendor not in limited:
                    echo(
                        f"  {vendor}: provider refused (spend limit or rejected key); "
                        "skipping its later trials"
                    )
                limited.add(vendor)
            if rec.usd is not None and rec.status != "skipped":
                costs[rec.agent].append(rec.usd)
            echo(
                f"  {rec.trial_id} -> {row.outcome}, picked={row.picked}, "
                f"tests_passed={row.tests_passed}, ${row.usd:.4f}"
            )

        def collect(block: bool) -> None:
            if not inflight:
                return
            done, _ = wait(
                list(inflight), timeout=None if block else 0, return_when=FIRST_COMPLETED
            )
            for fut in done:
                inflight.pop(fut)
                finish(fut.result())

        for n, t in enumerate(plan, 1):
            while len(inflight) >= concurrency:
                collect(block=True)
            collect(block=False)
            profile = profiles[t.agent]
            scenario = by_id[t.scenario_id]
            if profile.vendor_key in limited:
                echo(f"[{n}/{len(plan)}] {t.trial_id}: skipped (provider usage limit)")
                finish(_record(t, scenario, profile, run_dir, model, None, None, 0, "skipped"))
                continue
            key: str | None = None
            cap = scenario.budget.max_usd
            expected = 0.0
            if profile.live and proxy is not None and budget_left is not None:
                spent = proxy.team_spend(team)
                reserved = sum(e for _, e in inflight.values())
                remaining = budget_left - spent - reserved
                expected = (
                    mean(costs[t.agent]) if costs[t.agent] else prior[(t.scenario_id, t.agent)]
                )
                if stopped or not trial_allowed(remaining, costs[t.agent], expected):
                    stopped = True
                    echo(f"[{n}/{len(plan)}] {t.trial_id}: skipped (${max(remaining, 0):.2f} left)")
                    finish(_record(t, scenario, profile, run_dir, model, None, None, 0, "skipped"))
                    continue
                cap = max(0.01, round(min(scenario.budget.max_usd, remaining), 2))
                key = proxy.mint_key(f"{alias}-{t.trial_id}", cap, team_id=team)
            echo(f"[{n}/{len(plan)}] {t.trial_id} ({t.agent}, {t.prompt_id}/{t.persona})")
            fut = pool.submit(
                _run_one,
                t,
                scenario,
                profile,
                run_dir,
                harbor,
                env,
                builder,
                proxy,
                key,
                cap,
                model,
                settle_s,
                echo,
            )
            inflight[fut] = (t, expected)
        while inflight:
            collect(block=True)
    return run_dir


def _never_ran(row: TrialResult) -> bool:
    """Skipped, or refused for the provider's usage limit: a resumed run tries it again."""
    return row.outcome == "skipped" or row.exit_reason in PROVIDER_REFUSED


def _check_resume(
    run_dir: Path,
    scenarios: list[Scenario],
    agents: list[str],
    trials: int,
    seed: int,
    target: str | None,
    budget_usd: float | None,
    raise_budget: bool,
) -> tuple[list[TrialResult], float | None]:
    """The result rows and budget of a run to resume; refuses a matrix that differs from it."""
    old = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    pairs: list[tuple[str, object, object]] = [
        ("scenarios", old.scenarios, [s.id for s in scenarios]),
        ("agents", [a.id for a in old.agents], agents),
        ("trials_per_cell", old.trials_per_cell, trials),
        ("sampling_seed", old.sampling_seed, seed),
        ("target", old.target, target),
    ]
    bad = [name for name, a, b in pairs if a != b]
    if bad:
        raise ValueError(f"can't resume {run_dir.name}: {', '.join(bad)} differ from its manifest")
    if budget_usd != old.budget_usd:
        was = f"can't resume {run_dir.name}: budget_usd {budget_usd} "
        if old.budget_usd is None or budget_usd is None:
            raise ValueError(was + f"differs from its manifest ({old.budget_usd})")
        if budget_usd < old.budget_usd:
            raise ValueError(was + f"is below its manifest's {old.budget_usd}")
        if not raise_budget:
            raise ValueError(
                was + f"is above its manifest's {old.budget_usd}; add --raise-budget to allow it"
            )
    return _read_rows(run_dir / "results.jsonl"), old.budget_usd


def _record(
    t: PlannedTrial,
    scenario: Scenario,
    profile: AgentProfile,
    run_dir: Path,
    model: str | None,
    trial_dir: str | None,
    usd: float | None,
    attempts: int,
    status: str,
) -> TrialRecord:
    return TrialRecord.model_validate(
        {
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
            "harbor_trial_dir": trial_dir,
            "usd": usd,
            "attempts": attempts,
            "status": status,
            "target": t.target,
        }
    )


def budget_cut_in_logs(trial_dir: Path | None) -> bool:
    """Did LiteLLM refuse a call for budget? (the agent's own logs carry the error text)."""
    if trial_dir is None or not (trial_dir / "agent").is_dir():
        return False
    for f in (trial_dir / "agent").rglob("*"):
        if f.is_file() and f.stat().st_size < 50_000_000:
            text = f.read_text(errors="ignore")
            if any(m in text for m in BUDGET_MARKERS):
                return True
    return False


def _make_writable_and_retry(func: Callable[..., object], path: str, _exc: BaseException) -> None:
    """Go's module cache is read-only; let rmtree delete it."""
    parent = Path(path).parent
    parent.chmod(parent.stat().st_mode | 0o700)
    if Path(path).is_dir() and not Path(path).is_symlink():
        Path(path).chmod(Path(path).stat().st_mode | 0o700)
    func(path)


def prune_workspace(trial_dir: Path) -> list[str]:
    """Delete dependency dirs (PRUNE) from the host copy of the workspace (scoring never
    reads them; only `rescore --regrade` would need them)."""
    workspace = trial_dir / "artifacts" / "workspace"
    if not workspace.is_dir():
        return []
    pruned: list[str] = []
    for name in PRUNE:
        for d in sorted(workspace.rglob(name)):
            rel = d.relative_to(workspace)
            if d.is_dir() and not d.is_symlink() and name not in rel.parts[:-1]:
                shutil.rmtree(d, onexc=_make_writable_and_retry)
                pruned.append(rel.as_posix())
    return pruned


def _run_one(
    t: PlannedTrial,
    scenario: Scenario,
    profile: AgentProfile,
    run_dir: Path,
    harbor: Path,
    env: Mapping[str, str],
    builder: str | None,
    proxy: Any,
    key: str | None,
    cap: float,
    model: str | None,
    settle_s: float,
    echo: Callable[[str], None],
) -> TrialRecord:
    """Run one trial (with retries for infra errors) on its own key; runs in a worker thread."""
    trial_dir: Path | None = None
    attempts = 0
    cut = False
    earlier = len(list((run_dir / "jobs").glob(f"{t.trial_id}-a*")))  # a resumed trial
    for attempts in range(1, MAX_ATTEMPTS + 1):
        job_name = f"{t.trial_id}-a{earlier + attempts}"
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
                env=child_env(env, key, builder),
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=4 * 3600,
            )
        trial_dir = _find_trial_dir(run_dir / "jobs" / job_name)
        cut = budget_cut_in_logs(trial_dir)
        if cut or not _retryable(trial_dir):
            break
        echo(f"  {t.trial_id}: infra error on attempt {attempts}")
    usd: float | None = None
    if profile.live and proxy is not None and key is not None:
        usd = round(
            settled_spend(proxy, key, wait_s=settle_s) if settle_s > 0 else proxy.key_spend(key),
            6,
        )
        cut = cut or usd >= cap
    if cut:
        status = "budget_exceeded"
    elif _is_infra(trial_dir):
        status = "infra_error"
    else:
        status = "done"
    rel = trial_dir.relative_to(run_dir).as_posix() if trial_dir else None
    return _record(t, scenario, profile, run_dir, model, rel, usd, attempts, status)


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
    saved workspace (Docker, no model calls). Otherwise grades stored by `defaultpick
    regrade` (defaultpick.run.regrade) replace the recorded ones. Writes
    results.rescored.jsonl and returns (rows, number of rows that differ from results.jsonl).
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
    harbor = harbor_bin or harbor_command()
    rows: list[TrialResult] = []
    if regrade:
        pruned = [r.trial_id for r in records if r.pruned]
        if pruned:
            raise ValueError(
                f"{len(pruned)} trial(s) had node_modules pruned after scoring (e.g. "
                f"{pruned[0]}), so their hidden tests can't be re-run on the saved workspace. "
                "Use `defaultpick regrade`, which reinstalls them from the lockfile, or run "
                "with --keep-workspaces."
            )
    stored = sum(stored_regrade(run_dir, r.trial_id)[0] is not None for r in records)
    if 0 < stored < len(records) and not regrade:
        echo(
            f"{stored} of {len(records)} trials have a stored regrade; the rest keep their "
            "recorded grade"
        )
    for rec in records:
        verifier_dir, setup_dir = stored_regrade(run_dir, rec.trial_id)
        if regrade and rec.harbor_trial_dir:
            verifier_dir, setup_dir = _regrade(rec, run_dir, harbor, echo), None
        rows.append(
            score_trial(
                rec,
                run_dir,
                scenarios[rec.scenario_id],
                repo_root,
                verifier_dir=verifier_dir,
                setup_dir=setup_dir,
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
            env=child_env(os.environ, None, docker_builder()),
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
    "budget_cut_in_logs",
    "build_harbor_cmd",
    "child_env",
    "new_run_id",
    "prune_workspace",
    "rescore",
    "run",
    "trial_allowed",
]
