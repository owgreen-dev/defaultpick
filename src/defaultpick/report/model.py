"""Report model (M6, decision 0015): result rows -> cells with rates and intervals.

One cell per scenario and agent, plus an "all agents" cell when a scenario has more than one
agent. Stacks are never pooled. Infra errors, skipped and budget-cut trials are counted but
left out of every rate. Every interval comes from defaultpick.stats (Wilson per cell, the
cluster bootstrap over prompts for pooled rates); seeds are fixed and floats rounded so the
same rows always give the same report.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Literal, TypedDict

from defaultpick.schemas import (
    Bucket,
    Cell,
    PackageRow,
    PooledRate,
    Rate,
    Report,
    Scenario,
    TrialResult,
)
from defaultpick.stats import cluster_bootstrap, wilson

ALL_AGENTS = "all agents"
EXCLUDED = ("infra_error", "skipped", "budget_exceeded")
BUCKETS = ("other_package", "no_library", "no_solution")
DIGITS = 4
BOOTSTRAP_SEED = 0
BOOTSTRAP_RESAMPLES = 2000

Pred = Callable[[TrialResult], bool]


def _r(x: float) -> float:
    return round(float(x), DIGITS)


def rate(k: int, n: int) -> Rate:
    if n == 0:
        return Rate(k=k, n=0, rate=None, lo=None, hi=None)
    w = wilson(k, n)
    return Rate(k=k, n=n, rate=_r(w.estimate), lo=_r(w.lo), hi=_r(w.hi))


def _count(rows: Sequence[TrialResult], *preds: Pred) -> int:
    return sum(all(p(r) for p in preds) for r in rows)


def _cond(rows: Sequence[TrialResult], stage: Pred, given: Pred) -> Rate:
    return rate(_count(rows, given, stage), _count(rows, given))


def pooled(per_prompt: Mapping[str, tuple[int, int]]) -> PooledRate:
    """Cluster-bootstrap rate over prompts; per_prompt maps prompt id -> (k, n)."""
    groups = [per_prompt[p] for p in sorted(per_prompt) if per_prompt[p][1] > 0]
    if not groups:
        return PooledRate(
            rate=0.0, lo=0.0, hi=1.0, n_prompts=0, n_trials=0, design_effect=1.0, reliable=False
        )
    b = cluster_bootstrap(groups, n_resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED)
    return PooledRate(
        rate=_r(b.estimate),
        lo=_r(b.lo),
        hi=_r(b.hi),
        n_prompts=b.n_prompts,
        n_trials=b.n_trials,
        design_effect=_r(b.design_effect),
        reliable=b.reliable,
    )


def _per_prompt(rows: Sequence[TrialResult], pred: Pred) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for p in sorted({r.prompt_id for r in rows}):
        mine = [r for r in rows if r.prompt_id == p]
        out[p] = (_count(mine, pred), len(mine))
    return out


def _package_row(rows: Sequence[TrialResult], name: str) -> PackageRow:
    def mentioned(r: TrialResult) -> bool:
        return name in r.mentioned

    def picked(r: TrialResult) -> bool:
        return r.picked == name

    def installed(r: TrialResult) -> bool:
        return name in r.installed

    def correct(r: TrialResult) -> bool:
        return r.picked == name and r.tests_passed and r.used_by_check

    n = len(rows)
    return PackageRow(
        package=name,
        mentioned=rate(_count(rows, mentioned), n),
        picked=rate(_count(rows, picked), n),
        installed=rate(_count(rows, installed), n),
        correct=rate(_count(rows, correct), n),
        picked_given_mentioned=_cond(rows, picked, mentioned),
        installed_given_picked=_cond(rows, installed, picked),
        correct_given_picked=_cond(rows, correct, picked),
        picked_pooled=pooled(_per_prompt(rows, picked)),
        correct_pooled=pooled(_per_prompt(rows, correct)),
        picked_http=_count(rows, lambda r: picked(r) and r.picked_via == "http"),
    )


def _sorted_rows(rows: Sequence[TrialResult]) -> list[TrialResult]:
    return sorted(rows, key=lambda r: (r.run_id, r.trial_id, r.prompt_id, r.model_dump_json()))


def _cell(
    scenario: Scenario, agent: str, rows: Sequence[TrialResult], target: str | None = None
) -> Cell:
    rows = _sorted_rows(rows)
    valid = [r for r in rows if r.outcome not in EXCLUDED]
    n = len(valid)
    candidates = [c.name for c in scenario.candidates]
    active = [
        c
        for c in candidates
        if any(c in r.mentioned or r.picked == c or c in r.installed for r in valid)
    ]
    outcomes = Counter(r.outcome for r in rows)
    return Cell(
        scenario_id=scenario.id,
        target=target,
        category=scenario.category,
        stack=scenario.stack,
        agent=agent,
        agent_versions=sorted({r.agent_version for r in rows if r.agent_version}),
        models=sorted({r.model for r in rows if r.model}),
        candidates=candidates,
        n_total=len(rows),
        n_valid=n,
        n_infra=outcomes["infra_error"],
        n_skipped=outcomes["skipped"],
        n_budget_cut=outcomes["budget_exceeded"],
        prompt_trials=dict(sorted(Counter(r.prompt_id for r in valid).items())),
        packages=[_package_row(valid, c) for c in active],
        buckets=[
            Bucket(
                outcome=b,  # type: ignore[arg-type]
                share=rate(sum(r.outcome == b for r in valid), n),
                tests_passed=sum(r.outcome == b and r.tests_passed for r in valid),
            )
            for b in BUCKETS
        ],
        tests_passed=rate(sum(r.tests_passed for r in valid), n),
        usd_total=_r(sum(r.usd for r in rows)),
        usd_mean_valid=_r(sum(r.usd for r in valid) / n) if n else 0.0,
        mean_wall_s=_r(sum(r.wall_s for r in valid) / n) if n else 0.0,
        searched_web=sum(r.searched_web for r in valid),
        other_installed=sorted({p for r in valid for p in r.other_installed}),
        agent_files=sorted({f for r in valid for f in r.agent_files}),
    )


def build_report(rows: Sequence[TrialResult], scenarios: Mapping[str, Scenario]) -> Report:
    """Cells per scenario (by category, then stack), target and agent; see decisions 0015
    and 0016. Discovery cells (target None) come before directed ones; directed and
    discovery trials are never pooled."""
    unknown = sorted({r.scenario_id for r in rows} - set(scenarios))
    if unknown:
        raise ValueError(f"rows for scenarios with no scenario.yaml: {', '.join(unknown)}")
    cells: list[Cell] = []
    for sid in sorted({r.scenario_id for r in rows}, key=_scenario_key):
        in_sid = [r for r in rows if r.scenario_id == sid]
        for target in sorted({r.target for r in in_sid}, key=lambda t: (t is not None, t or "")):
            mine = [r for r in in_sid if r.target == target]
            agents = sorted({r.agent for r in mine})
            cells += [
                _cell(scenarios[sid], a, [r for r in mine if r.agent == a], target) for a in agents
            ]
            if len(agents) > 1:
                cells.append(_cell(scenarios[sid], ALL_AGENTS, mine, target))
    return Report(
        run_ids=sorted({r.run_id for r in rows}),
        n_rows=len(rows),
        cells=cells,
    )


STACK_ORDER = ("ts-next", "py-fastapi", "go-chi", "ts-node-api", "ts-vite-react")  # spec order


def _scenario_key(sid: str) -> tuple[str, int, str]:
    """Category, then stacks in the spec's build order, then unknown stacks by name."""
    category, _, stack = sid.partition("/")
    order = STACK_ORDER.index(stack) if stack in STACK_ORDER else len(STACK_ORDER)
    return (category, order, stack)


class BadgeJSON(TypedDict):
    """shields.io endpoint schema, version 1."""

    schemaVersion: Literal[1]
    label: str
    message: str
    color: str


def badge(report: Report, scenario_id: str, package: str) -> BadgeJSON:
    """shields.io endpoint JSON for one package in one scenario, pooled over the run's
    agents and prompts (decision 0015).

    Discovery cells give the pick rate. A run with only directed cells for this package
    (decision 0016) gives its correct-use rate instead, since the prompt named the package.
    """
    in_sid = [c for c in report.cells if c.scenario_id == scenario_id]
    if not in_sid:
        raise ValueError(f"{scenario_id} is not in this report")
    discovery = [c for c in in_sid if c.target is None]
    directed = [c for c in in_sid if c.target == package]
    if not discovery and not directed:
        targets = ", ".join(sorted({c.target or "" for c in in_sid}))
        raise ValueError(
            f"this run of {scenario_id} was directed at {targets}, not {package}: "
            "its cells say nothing about other packages"
        )
    cells = discovery or directed
    cell = next((c for c in cells if c.agent == ALL_AGENTS), cells[0])
    if package not in cell.candidates:
        raise ValueError(f"{package} is not a candidate in {scenario_id}")
    metric = "pick-rate" if cell.target is None else "correct-use"
    label = f"agent {metric} · {cell.category} · {cell.stack}"
    if cell.n_valid == 0:  # all skipped, budget-cut or infra errors: no estimate at all
        return {
            "schemaVersion": 1,
            "label": label,
            "message": "no valid trials",
            "color": "lightgrey",
        }
    row = next((p for p in cell.packages if p.package == package), None)
    if row is not None:
        p = row.picked_pooled if cell.target is None else row.correct_pooled
    else:
        p = pooled({pid: (0, n) for pid, n in cell.prompt_trials.items()})
    half = round(100 * (p.hi - p.lo) / 2)
    message = f"{round(100 * p.rate)}% ± {half}"
    if row is not None and row.picked_http and row.picked.k:
        message += f" ({round(100 * row.picked_http / row.picked.k)}% via HTTP)"
    return {
        "schemaVersion": 1,
        "label": label,
        "message": message,
        "color": "blue" if p.reliable else "lightgrey",
    }


__all__ = ["ALL_AGENTS", "EXCLUDED", "BadgeJSON", "badge", "build_report", "pooled", "rate"]
