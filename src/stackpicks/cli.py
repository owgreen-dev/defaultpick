"""Typer app: run, plan, rescore, compare, export. Commands are stubs until M1."""

from typing import Annotated

import typer

from stackpicks import __version__

app = typer.Typer(help="Measure whether coding agents pick and correctly use libraries.")


def _not_yet(milestone: str) -> None:
    typer.echo(f"Not implemented yet (arrives in {milestone}). See docs/SPEC.md.", err=True)
    raise typer.Exit(code=2)


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version, is_eager=True, help="Print the version."),
    ] = False,
) -> None:
    """StackPicks command line."""


@app.command()
def run() -> None:
    """Run a scenario matrix through Harbor (requires --budget-usd)."""
    _not_yet("M1")


@app.command()
def plan() -> None:
    """Expand the matrix and print trials and estimated cost."""
    _not_yet("M1")


@app.command()
def rescore() -> None:
    """Recompute results from saved trajectories without calling agents."""
    _not_yet("M1")


@app.command()
def compare() -> None:
    """Compare two runs for version regressions."""
    _not_yet("M6")


@app.command()
def export() -> None:
    """Export trajectories and results as a CC-BY dataset."""
    _not_yet("M8")
