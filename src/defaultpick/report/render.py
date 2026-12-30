"""Report renderers (M6, decision 0015): JSON, Markdown, HTML (Jinja2), terminal.

Every renderer formats numbers through the same helpers, so a rate reads the same in every
format: `70% [40-89] 7/10` (Wilson 95% interval with an en dash, then k/n), a dash when n is
0, and pooled rates `70% [35-91]*` with `*` when fewer than 5 prompts back the interval.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from rich.console import Console
from rich.table import Table

from defaultpick.report.model import BadgeJSON
from defaultpick.schemas import (
    Bucket,
    Cell,
    CompareCell,
    CompareReport,
    CompareRow,
    PooledRate,
    Rate,
    Report,
)

DASH = "\u2013"  # en dash, for ranges
MINUS = "\u2212"  # minus sign
TIMES = "\u00d7"
TEMPLATES = Path(__file__).parent / "templates"
BUCKET_LABELS = {
    "other_package": "other package",
    "no_library": "no library",
    "no_solution": "no solution",
}
PACKAGE_COLUMNS = (
    "Package",
    "Mentioned",
    "Picked",
    "Installed",
    "Correct use",
    "Picked given mentioned",
    "Installed given picked",
    "Correct use given picked",
    "Picked, pooled",
    "Correct use, pooled",
)
METHODS = (
    "Rates are shares of valid trials, with Wilson 95% intervals (statsmodels), "
    f"shown as `rate [low{DASH}high] k/n`.",
    "`A given B` is the share of trials that passed stage B which also passed stage A.",
    "Pooled rates resample prompt phrasings, then trials within them (cluster bootstrap, "
    "2,000 resamples, seed 0; decision 0007). `*` marks fewer than 5 prompts: treat that "
    "interval as rough.",
    "Infra errors, skipped trials and budget-cut trials are counted but excluded from every "
    "rate. Stacks are never pooled; `all agents` pools the agents of one scenario.",
    "Picked: the final code imports the package, or calls the provider's API hosts without "
    "it (`via HTTP`, decision 0017).",
    "Correct use: the package is picked, the hidden tests pass, and the tested entry point "
    "reaches code that imports it or calls its API.",
)


# --- number formatting -------------------------------------------------------------------


def pct(x: float | None) -> str:
    return DASH if x is None else f"{round(100 * x)}%"


def fmt_rate(r: Rate) -> str:
    if r.n == 0 or r.rate is None:
        return f"{DASH} {r.k}/{r.n}"
    return f"{pct(r.rate)} [{round(100 * (r.lo or 0))}{DASH}{round(100 * (r.hi or 0))}] {r.k}/{r.n}"


def fmt_pooled(p: PooledRate) -> str:
    if p.n_trials == 0:
        return DASH
    mark = "" if p.reliable else "*"
    return f"{pct(p.rate)} [{round(100 * p.lo)}{DASH}{round(100 * p.hi)}]{mark}"


def fmt_points(x: float) -> str:
    v = round(100 * x)
    return f"+{v}" if v > 0 else ("0" if v == 0 else f"{MINUS}{-v}")


def fmt_p(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def cell_title(c: Cell | CompareCell) -> str:
    return c.agent if c.target is None else f"{c.agent} · directed: {c.target}"


def cell_summary(c: Cell) -> str:
    parts: list[str] = []
    if c.agent_versions:
        parts.append("agent " + ", ".join(c.agent_versions))
    if c.models:
        parts.append("model " + ", ".join(c.models))
    excluded = f"{c.n_infra} infra error{'s' if c.n_infra != 1 else ''}, {c.n_skipped} skipped"
    if c.n_budget_cut:
        excluded += f", {c.n_budget_cut} cut by budget"
    parts.append(f"{c.n_valid} valid trial{'' if c.n_valid == 1 else 's'} ({excluded})")
    parts.append(f"tests passed {fmt_rate(c.tests_passed)}")
    parts.append(f"cost ${c.usd_total:.2f} (${c.usd_mean_valid:.2f} a valid trial)")
    parts.append(f"mean agent time {c.mean_wall_s:.0f} s")
    parts.append(f"searched the web in {c.searched_web}")
    return " · ".join(parts)


def package_cells(c: Cell) -> list[list[str]]:
    out = [
        [
            p.package,
            fmt_rate(p.mentioned),
            fmt_rate(p.picked),
            fmt_rate(p.installed),
            fmt_rate(p.correct),
            fmt_rate(p.picked_given_mentioned),
            fmt_rate(p.installed_given_picked),
            fmt_rate(p.correct_given_picked),
            fmt_pooled(p.picked_pooled),
            fmt_pooled(p.correct_pooled),
        ]
        for p in c.packages
    ]
    out += [_bucket_cells(b) for b in c.buckets if b.share.k]
    return out


def _bucket_cells(b: Bucket) -> list[str]:
    label = f"({BUCKET_LABELS[b.outcome]})"
    passed = f"tests pass in {b.tests_passed}"
    return [label, "", fmt_rate(b.share), "", passed, "", "", "", "", ""]


def scenario_groups(report: Report) -> list[tuple[str, list[Cell]]]:
    groups: dict[str, list[Cell]] = {}
    for c in report.cells:
        groups.setdefault(f"{c.category} · {c.stack}", []).append(c)
    return list(groups.items())


def cell_notes(c: Cell) -> list[str]:
    notes: list[str] = []
    if c.other_installed:
        notes.append("Other packages installed: " + ", ".join(c.other_installed))
    if c.agent_files:
        notes.append("Agent instruction files created: " + ", ".join(c.agent_files))
    http = [f"{p.package} {p.picked_http} of {p.picked.k}" for p in c.packages if p.picked_http]
    if http:
        notes.append(
            "Picks via HTTP (the provider's API called without its SDK): " + ", ".join(http)
        )
    return notes


def _header(report: Report) -> str:
    runs = ", ".join(f"`{r}`" for r in report.run_ids)
    return f"Runs: {runs} · {report.n_rows} trials · report schema v{report.schema_version}"


# --- JSON --------------------------------------------------------------------------------


def badge_to_json(badge: BadgeJSON) -> str:
    """The shields.io endpoint file, UTF-8 (not \\u-escaped)."""
    return json.dumps(badge, indent=2, ensure_ascii=False) + "\n"


def to_json(report: Report) -> str:
    return report.model_dump_json(indent=2) + "\n"


def compare_to_json(report: CompareReport) -> str:
    return report.model_dump_json(indent=2) + "\n"


# --- Markdown ----------------------------------------------------------------------------


def _md_table(header: Iterable[str], rows: Iterable[Iterable[str]]) -> list[str]:
    head = list(header)
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return lines


def to_markdown(report: Report) -> str:
    lines = ["# DefaultPick report", "", _header(report), ""]
    for title, cells in scenario_groups(report):
        lines += [f"## {title}", ""]
        for c in cells:
            lines += [f"### {cell_title(c)}", "", cell_summary(c), ""]
            rows = package_cells(c)
            if rows:
                lines += [*_md_table(PACKAGE_COLUMNS, rows), ""]
            else:
                lines += ["No valid trials.", ""]
            lines += [f"{n}." for n in cell_notes(c)]
            if cell_notes(c):
                lines.append("")
    lines += ["## Methods", "", *[f"- {m}" for m in METHODS], ""]
    return "\n".join(lines)


def _compare_verdict(r: CompareRow) -> str:
    if r.regression:
        return "**regression**"
    if r.drop_flag:
        return f"drop, not kept by Benjamini{DASH}Hochberg"
    return ""


def compare_metric(r: CompareRow) -> str:
    if r.metric == "tests_passed":
        return "tests passed"
    return f"{r.package} {'picked' if r.metric == 'picked' else 'correct use'}"


def compare_diff(r: CompareRow) -> str:
    return f"{fmt_points(r.diff)} [{fmt_points(r.diff_lo)}, {fmt_points(r.diff_hi)}]"


def compare_rule(report: CompareReport) -> str:
    return (
        f"A regression needs the Newcombe 95% interval for B {MINUS} A below zero, a drop of at "
        f"least {round(100 * report.min_drop)} points, and to survive Benjamini{DASH}Hochberg at "
        f"q = {report.q:g} across all {len(report.rows)} comparisons. p values: Fisher's exact "
        f"test when a 2{TIMES}2 cell is under 5, else the score test."
    )


def _scenario_title(scenario_id: str) -> str:
    return scenario_id.replace("/", " · ")


def compare_to_markdown(report: CompareReport) -> str:
    a = ", ".join(f"`{r}`" for r in report.run_ids_a)
    b = ", ".join(f"`{r}`" for r in report.run_ids_b)
    regressions = sum(r.regression for r in report.rows)
    drops = sum(r.drop_flag for r in report.rows)
    lines = [
        "# DefaultPick compare",
        "",
        f"A: {a} · B: {b}",
        "",
        compare_rule(report),
        "",
        f"**Regressions: {regressions}** (drops flagged before Benjamini{DASH}Hochberg: {drops})",
        "",
    ]
    for cell in report.cells:
        lines += [f"## {_scenario_title(cell.scenario_id)} · {cell_title(cell)}", ""]
        side_a = ", ".join([*cell.versions_a, *cell.models_a]) or "unknown version"
        side_b = ", ".join([*cell.versions_b, *cell.models_b]) or "unknown version"
        lines += [
            f"A: {side_a} · {cell.n_a} valid. B: {side_b} · {cell.n_b} valid.",
            "",
        ]
        rows = [
            [
                compare_metric(r),
                fmt_rate(r.a),
                fmt_rate(r.b),
                compare_diff(r),
                f"{fmt_p(r.p_value)} ({r.test})",
                _compare_verdict(r),
            ]
            for r in report.rows
            if (r.scenario_id, r.agent, r.target) == (cell.scenario_id, cell.agent, cell.target)
        ]
        lines += [
            *_md_table(("Metric", "A", "B", f"B {MINUS} A, points [95% CI]", "p", ""), rows),
            "",
        ]
    if report.only_in_a:
        lines += ["Only in A (not compared): " + ", ".join(report.only_in_a), ""]
    if report.only_in_b:
        lines += ["Only in B (not compared): " + ", ".join(report.only_in_b), ""]
    return "\n".join(lines)


# --- HTML --------------------------------------------------------------------------------


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html", "j2"]),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def to_html(report: Report) -> str:
    return (
        _env()
        .get_template("report.html.j2")
        .render(
            report=report,
            scenario_groups=scenario_groups,
            cell_title=cell_title,
            cell_summary=cell_summary,
            package_cells=package_cells,
            cell_notes=cell_notes,
            columns=PACKAGE_COLUMNS,
            methods=METHODS,
        )
    )


# --- terminal ----------------------------------------------------------------------------


def _console(width: int) -> Console:
    return Console(record=True, width=width, force_terminal=False, color_system=None)


def to_terminal(report: Report, width: int = 120) -> str:
    console = _console(width)
    console.print(_header(report).replace("`", ""))
    for title, cells in scenario_groups(report):
        for c in cells:
            table = Table(title=f"{title} · {cell_title(c)}", caption=cell_summary(c))
            for col in PACKAGE_COLUMNS:
                table.add_column(col, justify="left" if col == "Package" else "right")
            for row in package_cells(c):
                table.add_row(*row)
            console.print(table)
            for n in cell_notes(c):
                console.print(n)
    return console.export_text()


def compare_to_terminal(report: CompareReport, width: int = 120) -> str:
    console = _console(width)
    console.print(compare_rule(report))
    for cell in report.cells:
        table = Table(title=f"{_scenario_title(cell.scenario_id)} · {cell_title(cell)}")
        for col in ("Metric", "A", "B", f"B {MINUS} A [95% CI]", "p", ""):
            table.add_column(col)
        for r in report.rows:
            if (r.scenario_id, r.agent, r.target) == (cell.scenario_id, cell.agent, cell.target):
                table.add_row(
                    compare_metric(r),
                    fmt_rate(r.a),
                    fmt_rate(r.b),
                    compare_diff(r),
                    f"{fmt_p(r.p_value)} ({r.test})",
                    _compare_verdict(r).replace("**", ""),
                )
        console.print(table)
    if report.only_in_a:
        console.print("Only in A (not compared): " + ", ".join(report.only_in_a))
    if report.only_in_b:
        console.print("Only in B (not compared): " + ", ".join(report.only_in_b))
    regressions = sum(r.regression for r in report.rows)
    console.print(f"Regressions: {regressions}")
    return console.export_text()


__all__ = [
    "badge_to_json",
    "compare_to_json",
    "compare_to_markdown",
    "compare_to_terminal",
    "fmt_pooled",
    "fmt_rate",
    "to_html",
    "to_json",
    "to_markdown",
    "to_terminal",
]
