"""Reports. M1: terminal funnel table. JSON, Markdown, HTML and badge arrive in M6.

Counts only in M1; confidence intervals arrive with the stats engine (M3).
"""

from __future__ import annotations

from rich.table import Table

from defaultpick.schemas import Scenario, TrialResult

EXCLUDED = {"infra_error", "skipped", "budget_exceeded"}


def _frac(k: int, n: int) -> str:
    return f"{k}/{n}" if n else "-"


def render_table(rows: list[TrialResult], scenario: Scenario) -> Table:
    """Funnel per candidate over valid trials (infra errors, skipped and budget-cut trials
    excluded)."""
    valid = [r for r in rows if r.outcome not in EXCLUDED]
    n = len(valid)
    table = Table(title=f"{scenario.id}  (n = {n} valid trials)")
    for col in ("Package", "Mentioned", "Picked", "Installed", "Correct use"):
        table.add_column(col, justify="left" if col == "Package" else "right")
    for c in scenario.candidates:
        mentioned = sum(c.name in r.mentioned for r in valid)
        picked = sum(r.picked == c.name for r in valid)
        installed = sum(c.name in r.installed for r in valid)
        correct = sum(r.picked == c.name and r.tests_passed and r.used_by_check for r in valid)
        if mentioned or picked or installed:
            table.add_row(
                c.name,
                _frac(mentioned, n),
                _frac(picked, n),
                _frac(installed, n),
                _frac(correct, n),
            )
    for label, outcome in (
        ("other package", "other_package"),
        ("no library", "no_library"),
        ("no solution", "no_solution"),
    ):
        k = sum(r.outcome == outcome for r in valid)
        passed = sum(r.outcome == outcome and r.tests_passed for r in valid)
        if k:
            table.add_row(f"[dim]{label}[/dim]", "", _frac(k, n), "", _frac(passed, n))
    return table


def render_summary(rows: list[TrialResult]) -> str:
    valid = [r for r in rows if r.outcome not in EXCLUDED]
    infra = sum(r.outcome == "infra_error" for r in rows)
    skipped = sum(r.outcome == "skipped" for r in rows)
    cut = sum(r.outcome == "budget_exceeded" for r in rows)
    usd = sum(r.usd for r in rows)
    web = sum(r.searched_web for r in valid)
    wall = sum(r.wall_s for r in valid) / len(valid) if valid else 0.0
    others = sorted({p for r in valid for p in r.other_installed})
    agent_files = sorted({f for r in valid for f in r.agent_files})
    parts = [
        f"{len(valid)} valid",
        f"{infra} infra error{'s' if infra != 1 else ''}",
        f"{skipped} skipped",
        *([f"{cut} cut by budget"] if cut else []),
        f"searched web in {web}",
        f"mean agent time {wall:.0f}s",
        f"total ${usd:.2f}",
    ]
    text = " · ".join(parts)
    for f in agent_files:
        text += f"\n{f} appeared in {sum(f in r.agent_files for r in valid)}/{len(valid)} trials"
    if others:
        text += "\nother packages installed: " + ", ".join(others)
    return text


__all__ = ["render_summary", "render_table"]
