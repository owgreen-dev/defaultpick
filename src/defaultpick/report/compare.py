"""defaultpick compare (M6, decision 0015): version regressions between two runs.

Cells are matched by scenario, agent and target (directed runs, decision 0016). In each
matched cell the share of trials whose hidden tests passed is compared, and so is each
package's picked and correct-use rate (every candidate with any mention, pick or install
in either run). Each comparison is
defaultpick.stats.compare (Newcombe interval for b - a; Fisher's exact test when a 2x2 cell
is under 5, else the score test). A drop is flagged when the interval is below zero and the
drop is at least min_drop; it is a regression only if Benjamini-Hochberg at q, across every
comparison in the report, keeps it. Infra errors, skipped and budget-cut trials are left out.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from defaultpick.report.model import EXCLUDED, rate
from defaultpick.schemas import CompareCell, CompareReport, CompareRow, Scenario, TrialResult
from defaultpick.stats import Comparison, compare, flag_regressions

DIGITS = 4
Pred = Callable[[TrialResult], bool]


def _r(x: float) -> float:
    return round(float(x), DIGITS)


def _valid(rows: Sequence[TrialResult]) -> list[TrialResult]:
    return [r for r in rows if r.outcome not in EXCLUDED]


Key = tuple[str, str, str | None]
"""(scenario, agent, target): directed and discovery cells never match (decision 0016)."""


def _key(r: TrialResult) -> Key:
    return (r.scenario_id, r.agent, r.target)


def _label(key: Key) -> str:
    label = f"{key[0]} · {key[1]}"
    return label if key[2] is None else f"{label} · directed: {key[2]}"


def _sort(key: Key) -> tuple[str, str, bool, str]:
    return (key[0], key[1], key[2] is not None, key[2] or "")


def _active(rows: Sequence[TrialResult], candidates: Sequence[str]) -> list[str]:
    return [
        c
        for c in candidates
        if any(c in r.mentioned or r.picked == c or c in r.installed for r in rows)
    ]


def _one(
    key: Key,
    metric: str,
    package: str | None,
    a: Sequence[TrialResult],
    b: Sequence[TrialResult],
    pred: Pred,
    min_drop: float,
) -> tuple[dict[str, object], Comparison]:
    ka, kb = sum(map(pred, a)), sum(map(pred, b))
    head: dict[str, object] = {
        "scenario_id": key[0],
        "agent": key[1],
        "target": key[2],
        "metric": metric,
        "package": package,
        "a": rate(ka, len(a)),
        "b": rate(kb, len(b)),
    }
    return head, compare(ka, len(a), kb, len(b), min_drop=min_drop)


def _cell(key: Key, a: Sequence[TrialResult], b: Sequence[TrialResult]) -> CompareCell:
    return CompareCell(
        scenario_id=key[0],
        agent=key[1],
        target=key[2],
        versions_a=sorted({r.agent_version for r in a if r.agent_version}),
        versions_b=sorted({r.agent_version for r in b if r.agent_version}),
        models_a=sorted({r.model for r in a if r.model}),
        models_b=sorted({r.model for r in b if r.model}),
        n_a=len(a),
        n_b=len(b),
    )


def compare_runs(
    rows_a: Sequence[TrialResult],
    rows_b: Sequence[TrialResult],
    scenarios: Mapping[str, Scenario],
    min_drop: float = 0.10,
    q: float = 0.10,
) -> CompareReport:
    va, vb = _valid(rows_a), _valid(rows_b)
    keys_a, keys_b = {_key(r) for r in va}, {_key(r) for r in vb}
    matched = sorted(keys_a & keys_b, key=_sort)
    unknown = sorted({k[0] for k in matched} - set(scenarios))
    if unknown:
        raise ValueError(f"rows for scenarios with no scenario.yaml: {', '.join(unknown)}")

    cells: list[CompareCell] = []
    pending: list[tuple[dict[str, object], Comparison]] = []
    for key in matched:
        a = [r for r in va if _key(r) == key]
        b = [r for r in vb if _key(r) == key]
        cells.append(_cell(key, a, b))
        pending.append(_one(key, "tests_passed", None, a, b, lambda r: r.tests_passed, min_drop))
        candidates = [c.name for c in scenarios[key[0]].candidates]
        for pkg in _active([*a, *b], candidates):

            def picked(r: TrialResult, p: str = pkg) -> bool:
                return r.picked == p

            def correct(r: TrialResult, p: str = pkg) -> bool:
                return r.picked == p and r.tests_passed and r.used_by_check

            pending.append(_one(key, "picked", pkg, a, b, picked, min_drop))
            pending.append(_one(key, "correct", pkg, a, b, correct, min_drop))

    kept = flag_regressions([c for _, c in pending], q=q)
    rows = [
        CompareRow.model_validate(
            {
                **head,
                "diff": _r(c.diff.estimate),
                "diff_lo": _r(c.diff.lo),
                "diff_hi": _r(c.diff.hi),
                "p_value": _r(c.p_value),
                "test": c.test,
                "drop_flag": c.regression,
                "regression": flag,
            }
        )
        for (head, c), flag in zip(pending, kept, strict=True)
    ]
    return CompareReport(
        run_ids_a=sorted({r.run_id for r in rows_a}),
        run_ids_b=sorted({r.run_id for r in rows_b}),
        min_drop=min_drop,
        q=q,
        cells=cells,
        rows=rows,
        only_in_a=[_label(k) for k in sorted(keys_a - keys_b, key=_sort)],
        only_in_b=[_label(k) for k in sorted(keys_b - keys_a, key=_sort)],
    )


__all__ = ["compare_runs"]
