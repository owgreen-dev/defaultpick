"""Which cells of a discovery run get more trials (study 002, docs/studies/002-picks-and-use).

A cell (scenario and agent) is unclear when the Wilson lower bound of its most common pick is
below the upper bound of the next one. Unclear cells get one top-up, largest overlap first,
until the cap is reached.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from defaultpick.report.model import EXCLUDED
from defaultpick.schemas import TrialResult
from defaultpick.stats import wilson
from defaultpick.study import StudyError, pick_label


@dataclass(frozen=True)
class TopupCell:
    scenario_id: str
    agent: str
    model: str | None
    n_total: int
    n_valid: int
    top: str
    top_k: int
    runner_up: str | None
    """None when every valid trial made the same pick; it then counts as 0 of n."""
    runner_up_k: int
    overlap: float
    """Runner-up's upper bound minus the top pick's lower bound; above 0 is unclear."""
    usd: float
    """Expected cost of the top-up, from the cell's own mean cost per trial."""


@dataclass(frozen=True)
class Topup:
    n_cells: int
    selected: list[TopupCell]
    over_cap: list[TopupCell]
    already: list[TopupCell]
    """Still unclear, but already topped up once."""
    no_valid: list[tuple[str, str]]

    @property
    def usd(self) -> float:
        return sum(c.usd for c in self.selected)


def _cell(scenario: str, agent: str, rows: Sequence[TrialResult], trials: int) -> TopupCell | None:
    models = {r.model for r in rows if r.model}
    if len(models) > 1:
        raise StudyError(
            f"{scenario} with {agent} has more than one model: {', '.join(sorted(models))}"
        )
    labels = [pick_label(r) for r in rows if r.outcome not in EXCLUDED]
    n = len(labels)
    if n == 0:
        return None
    ranked = sorted(Counter(labels).items(), key=lambda kv: (-kv[1], kv[0]))
    top, top_k = ranked[0]
    runner_up, runner_up_k = ranked[1] if len(ranked) > 1 else (None, 0)
    return TopupCell(
        scenario_id=scenario,
        agent=agent,
        model=models.pop() if models else None,
        n_total=len(rows),
        n_valid=n,
        top=top,
        top_k=top_k,
        runner_up=runner_up,
        runner_up_k=runner_up_k,
        overlap=wilson(runner_up_k, n).hi - wilson(top_k, n).lo,
        usd=trials * sum(r.usd for r in rows) / len(rows),
    )


def plan_topup(
    rows: Sequence[TrialResult], trials: int = 10, cap_usd: float | None = None
) -> Topup:
    """Cells to top up with `trials` more trials. A cell with more than `trials` rows has had
    its top-up."""
    if any(r.target for r in rows):
        raise StudyError("the top-up rule is for discovery runs; directed rows were given")
    groups: dict[tuple[str, str], list[TrialResult]] = {}
    for r in rows:
        groups.setdefault((r.scenario_id, r.agent), []).append(r)
    unclear: list[TopupCell] = []
    no_valid: list[tuple[str, str]] = []
    for (scenario, agent), mine in sorted(groups.items()):
        cell = _cell(scenario, agent, mine, trials)
        if cell is None:
            no_valid.append((scenario, agent))
        elif cell.overlap > 0:
            unclear.append(cell)
    already = [c for c in unclear if c.n_total > trials]
    queue = sorted(
        (c for c in unclear if c.n_total <= trials),
        key=lambda c: (-c.overlap, c.scenario_id, c.agent),
    )
    take = len(queue)
    if cap_usd is not None:
        spent = 0.0
        for i, c in enumerate(queue):
            spent += c.usd
            if spent > cap_usd + 1e-9:
                take = i
                break
    return Topup(
        n_cells=len(groups),
        selected=queue[:take],
        over_cap=queue[take:],
        already=already,
        no_valid=no_valid,
    )
