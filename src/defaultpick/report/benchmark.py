"""Report cells as github-action-benchmark `customBiggerIsBetter` entries (M7)."""

from __future__ import annotations

from typing import TypedDict

from defaultpick.report.render import DASH, cell_title
from defaultpick.schemas import Cell, Rate, Report


class BenchmarkEntry(TypedDict):
    name: str
    unit: str
    value: float
    range: str
    extra: str


def _entry(cell: Cell, label: str, r: Rate) -> BenchmarkEntry | None:
    if r.rate is None or r.lo is None or r.hi is None:
        return None
    half = round(100 * (r.hi - r.lo) / 2, 1)
    return {
        "name": f"{cell.scenario_id} · {cell_title(cell)} · {label}",
        "unit": "%",
        "value": round(100 * r.rate, 1),
        "range": f"± {half:g}",
        "extra": f"{r.k}/{r.n} trials, 95% CI {100 * r.lo:.0f}{DASH}{100 * r.hi:.0f}%",
    }


def to_benchmark(report: Report) -> list[BenchmarkEntry]:
    """One entry per cell for tests passed, plus picked and correct use per active package.

    Names are stable across runs (scenario · agent[ · directed: target] · metric), since
    github-action-benchmark keys its history by name. Cells with no valid trials are left
    out. `range` is the half-width of the Wilson interval, in points.
    """
    out: list[BenchmarkEntry] = []
    for cell in report.cells:
        if cell.n_valid == 0:
            continue
        found = [_entry(cell, "tests passed", cell.tests_passed)]
        for p in cell.packages:
            found.append(_entry(cell, f"{p.package} picked", p.picked))
            found.append(_entry(cell, f"{p.package} correct use", p.correct))
        out += [e for e in found if e is not None]
    return out


__all__ = ["BenchmarkEntry", "to_benchmark"]
