"""Typer app: run, plan, rescore (M1); compare (M6) and export (M8) are still stubs."""

from __future__ import annotations

import secrets
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from stackpicks import __version__
from stackpicks.plan import expand
from stackpicks.report import render_summary, render_table
from stackpicks.run.runner import AGENTS
from stackpicks.run.runner import rescore as rescore_run
from stackpicks.run.runner import run as run_matrix
from stackpicks.schemas import Scenario, TrialResult, load_scenario
from stackpicks.stats import min_trials

app = typer.Typer(help="Measure whether coding agents pick and correctly use libraries.")
console = Console()
REPO_ROOT = Path(__file__).resolve().parents[2]


def _not_yet(milestone: str) -> None:
    typer.echo(f"Not implemented yet (arrives in {milestone}). See docs/SPEC.md.", err=True)
    raise typer.Exit(code=2)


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
    """StackPicks command line."""


ScenarioArgs = Annotated[
    list[Path], typer.Argument(help="Scenario dirs (scenarios/<category>/<stack>).")
]
AgentsOpt = Annotated[str, typer.Option("--agents", help="Comma-separated agents.")]
TrialsOpt = Annotated[
    int, typer.Option("--trials", min=1, help="Trials per scenario x agent cell.")
]
SeedOpt = Annotated[int | None, typer.Option("--seed", help="Sampling seed (random if omitted).")]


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
) -> None:
    """Run a scenario matrix through Harbor (live agents require --budget-usd)."""
    agent_list = _agents(agents)
    if any(AGENTS[a].live for a in agent_list) and budget_usd is None:
        typer.echo("--budget-usd is required when running a live agent.", err=True)
        raise typer.Exit(code=2)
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
        "Measured averages replace this bound in M4."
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
def compare() -> None:
    """Compare two runs for version regressions."""
    _not_yet("M6")


@app.command()
def export() -> None:
    """Export trajectories and results as a CC-BY dataset."""
    _not_yet("M8")
