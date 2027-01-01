"""Typer app: run, plan, rescore (M1), check-library (M5), report and compare (M6), export
and mcp (M8)."""

from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from defaultpick import __version__
from defaultpick.docker import docker_problem
from defaultpick.export import ExportError, export_run
from defaultpick.mcp_server import Api, build_server
from defaultpick.paths import data_root, from_source
from defaultpick.plan import estimate_cost, expand, load_history
from defaultpick.report import render_summary, render_table
from defaultpick.report.benchmark import to_benchmark
from defaultpick.report.compare import compare_runs
from defaultpick.report.model import badge, build_report
from defaultpick.report.render import (
    badge_to_json,
    compare_to_json,
    compare_to_markdown,
    compare_to_terminal,
    to_html,
    to_json,
    to_markdown,
    to_terminal,
)
from defaultpick.run.regrade import RegradeBusyError, regrade_run
from defaultpick.run.runner import AGENTS
from defaultpick.run.runner import rescore as rescore_run
from defaultpick.run.runner import run as run_matrix
from defaultpick.scenarios.directed import resolve_target
from defaultpick.scenarios.library_check import (
    Check,
    RunFn,
    evaluate,
    merge_rows,
    plan_checks,
    read_record,
    record_rows,
    run_checks,
    write_record,
)
from defaultpick.schemas import RunManifest, Scenario, TrialResult, load_scenario
from defaultpick.stats import min_trials
from defaultpick.study import StudyError, build_study, load_runs
from defaultpick.study import to_markdown as study_markdown
from defaultpick.topup import plan_topup

app = typer.Typer(help="Measure whether coding agents pick and correctly use libraries.")
console = Console()
REPO_ROOT = data_root()  # the repo, or the data inside the installed package


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


def _agents(value: str) -> list[str]:
    agents = [a.strip() for a in value.split(",") if a.strip()]
    unknown = [a for a in agents if a not in AGENTS]
    if unknown:
        raise typer.BadParameter(f"unknown agent(s) {unknown}; M1 supports {sorted(AGENTS)}")
    return agents


def _print_report(rows: list[TrialResult], scenarios: list[Scenario]) -> None:
    for s in scenarios:
        mine = [r for r in rows if r.scenario_id == s.id]
        console.print(render_table(mine, s))
        console.print(render_summary(mine))


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version, is_eager=True, help="Print the version."),
    ] = False,
) -> None:
    """DefaultPick command line."""


def _need_docker() -> None:
    if problem := docker_problem():
        typer.echo(problem, err=True)
        raise typer.Exit(code=2)


def _scenario_dir(ref: Path) -> Path | None:
    """A scenario folder, or the built-in scenario with that id ('email/ts-next')."""
    if (ref / "scenario.yaml").is_file():
        return ref
    parts = ref.parts[1:] if ref.parts[:1] == ("scenarios",) else ref.parts
    if len(parts) != 2 or ".." in parts:
        return None
    d = REPO_ROOT / "scenarios" / parts[0] / parts[1]
    return d if (d / "scenario.yaml").is_file() else None


def _scenario_dirs(paths: list[Path]) -> list[Path]:
    """Refuse anything that isn't a scenario up front (a glob like scenarios/*/* also
    matches scenarios/_shared/...), instead of failing with a traceback later."""
    dirs = [_scenario_dir(p) for p in paths]
    bad = [str(p) for p, d in zip(paths, dirs, strict=True) if d is None]
    if bad:
        raise typer.BadParameter(
            f"not a scenario folder (no scenario.yaml) or id: {', '.join(bad)}. "
            "Use <category>/<stack>, e.g. email/ts-next; `defaultpick scenarios` lists them."
        )
    return [d for d in dirs if d is not None]


ScenarioArgs = Annotated[
    list[Path],
    typer.Argument(
        help="Scenario ids (<category>/<stack>, see `defaultpick scenarios`) or folders.",
        callback=_scenario_dirs,
    ),
]
AgentsOpt = Annotated[str, typer.Option("--agents", help="Comma-separated agents.")]
TrialsOpt = Annotated[
    int, typer.Option("--trials", min=1, help="Trials per scenario x agent cell.")
]
SeedOpt = Annotated[int | None, typer.Option("--seed", help="Sampling seed (random if omitted).")]


@app.command("scenarios")
def list_scenarios() -> None:
    """List the built-in scenario ids."""
    root = REPO_ROOT / "scenarios"
    for ref in sorted(
        p.parent.relative_to(root).as_posix() for p in root.glob("*/*/scenario.yaml")
    ):
        typer.echo(ref)


@app.command()
def run(
    scenarios: ScenarioArgs,
    agents: AgentsOpt = "claude-code",
    trials: TrialsOpt = 30,
    budget_usd: Annotated[
        float | None,
        typer.Option("--budget-usd", min=0.01, help="Hard USD cap (LiteLLM key max_budget)."),
    ] = None,
    seed: SeedOpt = None,
    model: Annotated[
        str | None, typer.Option(help="Override the agent model (provider/name).")
    ] = None,
    solution: Annotated[
        str | None, typer.Option(help="Reference solution for the oracle agent.")
    ] = None,
    runs_dir: Annotated[Path, typer.Option(help="Where run directories go.")] = Path("runs"),
    concurrency: Annotated[
        int,
        typer.Option(min=1, max=8, help="Trials run at the same time (each takes 2 CPUs, 2 GB)."),
    ] = 1,
    keep_workspaces: Annotated[
        bool,
        typer.Option(
            help="Keep dependency dirs (node_modules, .venv, .gomodcache) in saved "
            "workspaces (needed for rescore --regrade)."
        ),
    ] = False,
    dry_run: Annotated[
        bool, typer.Option(help="Print the expected cost from recorded runs; run nothing.")
    ] = False,
    package: Annotated[
        str | None,
        typer.Option(
            help="Directed mode: every prompt names this candidate (name or package), so the "
            "run measures correct use."
        ),
    ] = None,
    resume: Annotated[
        str | None,
        typer.Option(
            help="Finish a stopped run (run id under --runs-dir). Give the same scenarios, "
            "agents, trials, seed and budget; trials without a result, or skipped, run."
        ),
    ] = None,
    raise_budget: Annotated[
        bool,
        typer.Option(
            "--raise-budget",
            help="With --resume: allow a --budget-usd above the run's original. It is the "
            "run's new total, including what was already spent.",
        ),
    ] = False,
) -> None:
    """Run a scenario matrix through Harbor (live agents require --budget-usd)."""
    agent_list = _agents(agents)
    resume_dir = runs_dir / resume if resume else None
    if raise_budget and resume_dir is None:
        typer.echo("--raise-budget only works with --resume", err=True)
        raise typer.Exit(code=2)
    if resume_dir is not None and not (resume_dir / "manifest.json").is_file():
        typer.echo(f"no run {resume} in {runs_dir}", err=True)
        raise typer.Exit(code=2)
    if package is not None:
        try:
            names = {resolve_target(load_scenario(s), package).name for s in scenarios}
        except ValueError as e:
            typer.echo(str(e), err=True)
            raise typer.Exit(code=2) from e
        if len(names) != 1:
            typer.echo(f"{package!r} names different candidates: {sorted(names)}", err=True)
            raise typer.Exit(code=2)
        package = names.pop()
    if dry_run:
        _dry_run(scenarios, agent_list, trials, seed or 0, budget_usd, model, runs_dir, package)
        return
    if any(AGENTS[a].live for a in agent_list) and budget_usd is None:
        typer.echo("--budget-usd is required when running a live agent.", err=True)
        raise typer.Exit(code=2)
    _need_docker()
    seed = seed if seed is not None else secrets.randbelow(2**31)
    try:
        run_dir = run_matrix(
            scenarios,
            agent_list,
            trials,
            budget_usd,
            seed,
            runs_dir,
            REPO_ROOT,
            model=model,
            solution=solution,
            echo=lambda m: typer.echo(m, err=True),
            concurrency=concurrency,
            keep_workspaces=keep_workspaces,
            target=package,
            resume=resume_dir,
            raise_budget=raise_budget,
        )
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=2) from e
    rows = [
        TrialResult.model_validate_json(x)
        for x in (run_dir / "results.jsonl").read_text().splitlines()
    ]
    _print_report(rows, [load_scenario(s) for s in scenarios])
    typer.echo(f"run_id: {run_dir.name}  ({run_dir})")


def _dry_run(
    scenario_dirs: list[Path],
    agent_list: list[str],
    trials: int,
    seed: int,
    budget_usd: float | None,
    model: str | None,
    runs_dir: Path,
    package: str | None = None,
) -> None:
    scenarios = [load_scenario(s) for s in scenario_dirs]
    planned = expand(scenarios, agent_list, trials, seed, target=package)
    models = {a: (model or AGENTS[a].model) if AGENTS[a].live else None for a in agent_list}
    history = load_history([runs_dir, REPO_ROOT / "traces" / "golden"])
    cells = estimate_cost(planned, {s.id: s for s in scenarios}, history, models)
    console = Console(file=sys.stdout, width=120, force_terminal=False, no_color=True)
    console.print("dry run: no agents run, nothing spent")
    if package is not None:
        console.print(f"directed: {package} (every prompt names it)")
    console.print(
        f"{'scenario':26} {'agent':12} {'model':18} {'trials':>6} "
        f"{'per trial':>9} {'total':>8}  estimate from"
    )
    for c in cells:
        source = f"{c.source} (n={c.n_measured})" if c.n_measured else c.source
        console.print(
            f"{c.scenario_id:26} {c.agent:12} {c.model or '-':18} {c.trials:>6} "
            f"{'$' + format(c.per_trial, '.2f'):>9} {'$' + format(c.total, '.2f'):>8}  {source}"
        )
    total = sum(c.total for c in cells)
    line = f"estimated total: ${total:.2f}"
    if budget_usd is not None:
        if total > budget_usd:
            line += (
                f", more than the ${budget_usd:.2f} budget: the run stops scheduling "
                "when the budget runs low and marks the rest skipped"
            )
        else:
            line += f", within the ${budget_usd:.2f} budget"
    console.print(line)


@app.command()
def plan(
    scenarios: ScenarioArgs,
    agents: AgentsOpt = "claude-code",
    trials: Annotated[
        int | None,
        typer.Option("--trials", min=1, help="Trials per scenario x agent cell (default 30)."),
    ] = None,
    seed: SeedOpt = None,
    target_halfwidth: Annotated[
        float | None,
        typer.Option(
            "--target-halfwidth",
            min=0.001,
            max=0.5,
            help="Trials per cell for this worst-case 95% half-width (0.10 = ±10 points).",
        ),
    ] = None,
) -> None:
    """Expand the matrix and print trials with an upper-bound cost estimate."""
    if trials is not None and target_halfwidth is not None:
        typer.echo("give --trials or --target-halfwidth, not both", err=True)
        raise typer.Exit(code=2)
    if target_halfwidth is not None:
        trials = min_trials(target_halfwidth)
        typer.echo(
            f"{trials} trials per cell for a 95% interval of ±{target_halfwidth * 100:g} points "
            "at worst (p = 0.5)"
        )
    agent_list = _agents(agents)
    loaded = [load_scenario(s) for s in scenarios]
    by_id = {s.id: s for s in loaded}
    planned = expand(loaded, agent_list, trials or 30, seed if seed is not None else 0)
    for t in planned:
        typer.echo(f"{t.trial_id}  {t.agent}  {t.prompt_id}/{t.persona}")
    bound = sum(by_id[t.scenario_id].budget.max_usd for t in planned if AGENTS[t.agent].live)
    typer.echo(
        f"{len(planned)} trials; worst-case cost ${bound:.2f} (scenario max_usd per trial). "
        "`defaultpick run --dry-run` estimates from recorded costs."
    )


@app.command()
def rescore(
    run_id: Annotated[str, typer.Argument(help="Run id (a directory under --runs-dir).")],
    regrade: Annotated[
        bool, typer.Option(help="Re-run hidden tests on saved workspaces (Docker, no agent).")
    ] = False,
    runs_dir: Annotated[Path, typer.Option(help="Where run directories are.")] = Path("runs"),
) -> None:
    """Recompute results from saved trajectories and workspaces without calling agents."""
    run_dir = runs_dir / run_id
    if not (run_dir / "manifest.json").is_file():
        typer.echo(f"no run at {run_dir}", err=True)
        raise typer.Exit(code=2)
    rows, mismatches = rescore_run(
        run_dir, REPO_ROOT, regrade=regrade, echo=lambda m: typer.echo(m, err=True)
    )
    ids = sorted({r.scenario_id for r in rows})
    _print_report(rows, [load_scenario(REPO_ROOT / "scenarios" / i) for i in ids])
    same = len(rows) - mismatches
    typer.echo(
        f"{same}/{len(rows)} rows identical to results.jsonl "
        f"(written to {run_dir / 'results.rescored.jsonl'})"
    )
    if mismatches:
        sys.exit(1)


@app.command()
def regrade(
    run_id: Annotated[str, typer.Argument(help="Run id (a directory under --runs-dir).")],
    scenario: Annotated[
        list[str] | None, typer.Option(help="Only this scenario id (repeatable).")
    ] = None,
    concurrency: Annotated[
        int, typer.Option(min=1, max=4, help="Trials regraded at the same time.")
    ] = 1,
    runs_dir: Annotated[Path, typer.Option(help="Where run directories are.")] = Path("runs"),
) -> None:
    """Re-run the current hidden tests on a run's saved workspaces, with dependencies
    reinstalled from each lockfile (Docker, $0). Resumable; then use `rescore`."""
    run_dir = runs_dir / run_id
    if not (run_dir / "manifest.json").is_file():
        typer.echo(f"no run at {run_dir}", err=True)
        raise typer.Exit(code=2)
    known = RunManifest.model_validate_json((run_dir / "manifest.json").read_text()).scenarios
    if unknown := sorted(set(scenario or []) - set(known)):
        typer.echo(f"not in this run: {', '.join(unknown)}", err=True)
        raise typer.Exit(code=2)
    _need_docker()
    try:
        failed = regrade_run(
            run_dir,
            REPO_ROOT,
            scenarios=scenario or None,
            concurrency=concurrency,
            echo=lambda m: typer.echo(m, err=True),
        )
    except RegradeBusyError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
    if failed:
        typer.echo(f"{len(failed)} trial(s) not graded: {', '.join(failed)}", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"regraded; now run: defaultpick rescore {run_id}")


LIBRARY_RECORD = (  # an installed package must not write into itself
    REPO_ROOT / "traces" / "golden" / "m5" / "library-check.jsonl"
    if from_source()
    else Path("library-check.jsonl")
)
LIBRARY_SEED = 5


def library_run_fn(runs_dir: Path, seed: int) -> RunFn:
    """One check through the normal runner (Harbor, Docker; oracle and nop cost $0)."""

    def run_one(check: Check) -> list[TrialResult]:
        run_dir = run_matrix(
            [check.scenario_dir],
            [check.agent],
            1,
            None,
            seed,
            runs_dir,
            REPO_ROOT,
            solution=check.reference,
        )
        text = (run_dir / "results.jsonl").read_text()
        return [TrialResult.model_validate_json(x) for x in text.splitlines() if x.strip()]

    return run_one


@app.command("check-library")
def check_library(
    scenarios: Annotated[
        list[Path] | None,
        typer.Argument(
            help="Scenario ids or folders to re-check (default: every scenario).",
            callback=lambda paths: _scenario_dirs(paths or []),  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
        ),
    ] = None,
    record: Annotated[
        Path,
        typer.Option(help="Golden record to update (rows of re-checked scenarios are replaced)."),
    ] = LIBRARY_RECORD,
    runs_dir: Annotated[Path, typer.Option(help="Where run directories go.")] = Path(
        "runs/library-check"
    ),
    lanes: Annotated[
        int, typer.Option(min=1, max=8, help="Trials run at the same time (2 CPUs, 4 GB each).")
    ] = 2,
) -> None:
    """M5 acceptance: every reference through the oracle and the untouched fixture (nop), $0."""
    dirs = scenarios or sorted(
        p.parent for p in (REPO_ROOT / "scenarios").glob("*/*/scenario.yaml")
    )
    checks = plan_checks(dirs)
    _need_docker()
    typer.echo(f"{len(checks)} trials in {len(dirs)} scenarios, {lanes} at a time", err=True)
    pairs = run_checks(
        checks, library_run_fn(runs_dir, LIBRARY_SEED), lanes, lambda m: typer.echo(m, err=True)
    )
    rows = merge_rows(read_record(record), record_rows(pairs))
    write_record(record, rows)
    failed = 0
    for d in dirs:
        sc = load_scenario(d)
        problems = evaluate(sc, rows)
        failed += bool(problems)
        typer.echo(f"{sc.id:32} {'ok' if not problems else 'FAIL: ' + '; '.join(problems)}")
    typer.echo(f"{len(dirs) - failed} of {len(dirs)} scenarios pass; record: {record}")
    if failed:
        raise typer.Exit(code=1)


def _load_run(run: str, runs_dir: Path) -> list[TrialResult]:
    """Rows of a run given as a directory with results.jsonl, a run id under runs_dir, or a
    recorded run (golden/<milestone>/<name>)."""
    places = [Path(run), runs_dir / run]
    if run.startswith("golden/") and ".." not in Path(run).parts:
        places.append(REPO_ROOT / "traces" / run)
    for d in places:
        f = d / "results.jsonl"
        if f.is_file():
            return [
                TrialResult.model_validate_json(x) for x in f.read_text().splitlines() if x.strip()
            ]
    typer.echo(f"no results.jsonl in {run} or {runs_dir / run}", err=True)
    raise typer.Exit(code=2)


def _scenarios_for(rows: list[TrialResult]) -> dict[str, Scenario]:
    ids = sorted({r.scenario_id for r in rows})
    return {i: load_scenario(REPO_ROOT / "scenarios" / i) for i in ids}


def _emit(text: str, out: Path | None) -> None:
    if out is None:
        typer.echo(text, nl=False)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    typer.echo(f"wrote {out}", err=True)


RunArg = Annotated[str, typer.Argument(help="Run id under --runs-dir, or a run directory.")]
RunsDirOpt = Annotated[Path, typer.Option(help="Where run directories are.")]
OutOpt = Annotated[Path | None, typer.Option(help="Write to this file instead of stdout.")]


@app.command()
def report(
    run: RunArg,
    format: Annotated[
        str,
        typer.Option(
            help="terminal, json, markdown, html, badge (shields.io endpoint JSON) or "
            "benchmark (github-action-benchmark customBiggerIsBetter JSON)."
        ),
    ] = "terminal",
    scenario: Annotated[
        str | None, typer.Option(help="Badge: scenario id, e.g. email/ts-next.")
    ] = None,
    package: Annotated[str | None, typer.Option(help="Badge: the package to report.")] = None,
    runs_dir: RunsDirOpt = Path("runs"),
    out: OutOpt = None,
    width: Annotated[int, typer.Option(help="Terminal width.")] = 160,
) -> None:
    """Report a run: rates with intervals per scenario and agent (decision 0015)."""
    renderers = {"terminal", "json", "markdown", "html", "badge", "benchmark"}
    if format not in renderers:
        typer.echo(f"--format must be one of {', '.join(sorted(renderers))}", err=True)
        raise typer.Exit(code=2)
    if format == "badge" and (scenario is None or package is None):
        typer.echo("--format badge needs --scenario and --package", err=True)
        raise typer.Exit(code=2)
    rows = _load_run(run, runs_dir)
    rep = build_report(rows, _scenarios_for(rows))
    if format == "badge":
        try:
            text = badge_to_json(badge(rep, scenario or "", package or ""))
        except ValueError as e:
            typer.echo(str(e), err=True)
            raise typer.Exit(code=2) from e
    elif format == "json":
        text = to_json(rep)
    elif format == "benchmark":
        text = json.dumps(to_benchmark(rep), indent=2, ensure_ascii=False) + "\n"
    elif format == "markdown":
        text = to_markdown(rep)
    elif format == "html":
        text = to_html(rep)
    else:
        text = to_terminal(rep, width=width)
    _emit(text, out)


@app.command()
def compare(
    run_a: Annotated[str, typer.Argument(help="Before: run id or run directory.")],
    run_b: Annotated[str, typer.Argument(help="After: run id or run directory.")],
    format: Annotated[str, typer.Option(help="terminal, json or markdown.")] = "terminal",
    min_drop: Annotated[
        float, typer.Option(min=0.0, max=1.0, help="Smallest drop that counts (0.10 = 10 points).")
    ] = 0.10,
    q: Annotated[
        float, typer.Option(min=0.0, max=1.0, help="Benjamini-Hochberg false discovery rate.")
    ] = 0.10,
    fail_on_regression: Annotated[
        bool, typer.Option(help="Exit 1 when any regression is flagged (for CI).")
    ] = False,
    runs_dir: RunsDirOpt = Path("runs"),
    out: OutOpt = None,
    width: Annotated[int, typer.Option(help="Terminal width.")] = 160,
) -> None:
    """Compare two runs for version regressions (Newcombe, Fisher, Benjamini-Hochberg)."""
    if format not in {"terminal", "json", "markdown"}:
        typer.echo("--format must be one of json, markdown, terminal", err=True)
        raise typer.Exit(code=2)
    rows_a, rows_b = _load_run(run_a, runs_dir), _load_run(run_b, runs_dir)
    rep = compare_runs(rows_a, rows_b, _scenarios_for(rows_a + rows_b), min_drop=min_drop, q=q)
    if format == "json":
        text = compare_to_json(rep)
    elif format == "markdown":
        text = compare_to_markdown(rep)
    else:
        text = compare_to_terminal(rep, width=width)
    _emit(text, out)
    if fail_on_regression and any(r.regression for r in rep.rows):
        raise typer.Exit(code=1)


@app.command()
def export(
    run: RunArg,
    out: Annotated[Path, typer.Option("--out", help="Folder to write the dataset to.")],
    runs_dir: RunsDirOpt = Path("runs"),
    attribution: Annotated[
        str, typer.Option(help="Who to credit under CC BY 4.0.")
    ] = "DefaultPick",
    gitleaks: Annotated[str, typer.Option(help="gitleaks binary to scan with.")] = "gitleaks",
    force: Annotated[
        bool, typer.Option(help="Replace --out if it exists (only after a clean scan).")
    ] = False,
    reviewed: Annotated[
        Path | None,
        typer.Option(
            help="JSON lines of reviewed gitleaks findings (sha256 and why): these values are "
            "replaced with [redacted]. Any other finding still stops the export."
        ),
    ] = None,
) -> None:
    """Export a run's ATIF trajectories and results as a CC-BY dataset, after a gitleaks
    scan (decision 0018). Workspaces and raw agent logs are left out."""
    run_dir = Path(run) if (Path(run) / "results.jsonl").is_file() else runs_dir / run
    try:
        m = export_run(
            run_dir,
            out,
            REPO_ROOT,
            attribution=attribution,
            gitleaks=gitleaks,
            force=force,
            reviewed=reviewed,
        )
    except ExportError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
    typer.echo(
        f"exported {m.n_results} results and {len(m.trajectories)} trajectories "
        f"({len(m.missing_trajectories)} trials without one) to {out}; "
        f"{m.gitleaks.findings} gitleaks findings ({m.gitleaks.version})"
        + (f", {m.redacted_values} reviewed values redacted" if m.redacted_values else "")
    )


def _run_dirs(runs: list[str], runs_dir: Path) -> list[Path]:
    """Each run as given if it holds results, else under runs_dir if it exists there."""
    out: list[Path] = []
    for r in runs:
        under = runs_dir / r
        out.append(
            Path(r) if (Path(r) / "results.jsonl").is_file() or not under.exists() else under
        )
    return out


@app.command()
def study(
    runs: Annotated[
        list[str], typer.Argument(help="Run ids under --runs-dir, or run directories.")
    ],
    out: Annotated[Path, typer.Option("--out", help="Folder for study.md and study.json.")],
    runs_dir: RunsDirOpt = Path("runs"),
    harness: Annotated[
        str, typer.Option(help="The two agents that share a model, compared in Q3: a,b.")
    ] = "claude-code,opencode",
    q: Annotated[float, typer.Option(min=0.001, max=0.5, help="Benjamini-Hochberg level.")] = 0.10,
) -> None:
    """Study 001 analysis over discovery runs: picked vs works, build paths, harness vs
    model (docs/studies/001-picked-vs-works/plan.md, decision 0019)."""
    pair = [a.strip() for a in harness.split(",") if a.strip()]
    if len(pair) != 2 or pair[0] == pair[1]:
        typer.echo("--harness must name two agents, e.g. claude-code,opencode", err=True)
        raise typer.Exit(code=2)
    try:
        rows = load_runs(_run_dirs(runs, runs_dir))
        known = {
            i: load_scenario(REPO_ROOT / "scenarios" / i)
            for i in sorted({r.scenario_id for r in rows})
            if (REPO_ROOT / "scenarios" / i / "scenario.yaml").is_file()
        }
        result = build_study(rows, known, harness=(pair[0], pair[1]), q=q)
    except StudyError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
    if out.exists() and not out.is_dir():
        typer.echo(f"--out {out} is not a folder", err=True)
        raise typer.Exit(code=1)
    out.mkdir(parents=True, exist_ok=True)
    (out / "study.json").write_text(result.model_dump_json(indent=2) + "\n")
    (out / "study.md").write_text(study_markdown(result))
    typer.echo(
        f"{len(result.cells)} cells, {result.n_rows} trials from {len(result.runs)} run(s); "
        f"wrote {out / 'study.md'} and {out / 'study.json'}"
    )


def _with_provider(agent: str, model: str) -> str:
    """Rows store the bare model name; `run --model` wants provider/name."""
    default = AGENTS[agent].model if agent in AGENTS else None
    if "/" in model or not default or "/" not in default:
        return model
    return f"{default.split('/', 1)[0]}/{model}"


@app.command()
def topup(
    runs: Annotated[
        list[str], typer.Argument(help="Run ids under --runs-dir, or run directories.")
    ],
    trials: Annotated[int, typer.Option("--trials", min=1, help="Trials to add per cell.")] = 10,
    cap_usd: Annotated[
        float | None,
        typer.Option("--cap-usd", min=0.01, help="Leave out cells past this expected cost."),
    ] = None,
    runs_dir: RunsDirOpt = Path("runs"),
) -> None:
    """List the cells whose top pick is unclear, and the commands that add trials to them.
    Give all runs of the cells, top-ups included: a cell is topped up once. Runs nothing."""
    try:
        p = plan_topup(load_runs(_run_dirs(runs, runs_dir)), trials, cap_usd)
    except StudyError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
    n_unclear = len(p.selected) + len(p.over_cap) + len(p.already)
    typer.echo(f"{n_unclear} of {p.n_cells} cells unclear")
    for title, cells in (
        ("top up", p.selected),
        ("over the cap", p.over_cap),
        ("topped up already", p.already),
    ):
        for c in cells:
            typer.echo(
                f"  {title}: {c.scenario_id} {c.agent}: {c.top} {c.top_k}/{c.n_valid} vs "
                f"{c.runner_up or 'any other'} {c.runner_up_k}/{c.n_valid}, "
                f"overlap {c.overlap * 100:.0f} points"
            )
    for scenario_id, agent in p.no_valid:
        typer.echo(f"  no valid trials: {scenario_id} {agent}")
    if not p.selected:
        return
    typer.echo(f"{trials * len(p.selected)} trials, about ${p.usd:.2f}. Add --budget-usd and run:")
    for agent, model in sorted({(c.agent, c.model or "") for c in p.selected}):
        ids = sorted(
            c.scenario_id for c in p.selected if (c.agent, c.model or "") == (agent, model)
        )
        typer.echo(
            f"defaultpick run {' '.join('scenarios/' + i for i in ids)} --agents {agent} "
            + (f"--model {_with_provider(agent, model)} " if model else "")
            + f"--trials {trials}"
        )


@app.command()
def mcp(
    runs_dir: RunsDirOpt = Path("runs"),
) -> None:
    """Serve the MCP tools (plan_run, estimate_cost, run, get_report, study_results)
    over stdio. They only plan, estimate and report: nothing here starts agents or spends money."""
    build_server(Api(repo_root=REPO_ROOT, runs_dir=runs_dir.resolve())).run("stdio")
