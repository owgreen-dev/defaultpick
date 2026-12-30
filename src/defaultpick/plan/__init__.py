"""Planner: expands scenario x prompt x persona x agent x trial, seeded and interleaved."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import mean

from defaultpick.schemas import Scenario, TrialResult


@dataclass(frozen=True)
class PlannedTrial:
    trial_id: str
    scenario_id: str
    prompt_id: str
    persona: str
    agent: str
    index: int
    target: str | None = None
    """Directed mode: the candidate the prompt names (None = discovery)."""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _deal(prompts: list[str], personas: list[str], rng: random.Random) -> list[tuple[str, str]]:
    """Each (prompt, persona) once, prompts cycling fastest, from a seeded shuffle.

    Round r pairs the j-th shuffled prompt with persona (j + r) mod len(personas), so over
    len(personas) rounds each prompt meets every persona exactly once.
    """
    ps, qs = prompts[:], personas[:]
    rng.shuffle(ps)
    rng.shuffle(qs)
    order: list[tuple[str, str]] = []
    for r in range(len(qs)):
        order.extend((p, qs[(j + r) % len(qs)]) for j, p in enumerate(ps))
    return order


def expand(
    scenarios: list[Scenario],
    agents: list[str],
    trials: int,
    seed: int,
    target: str | None = None,
) -> list[PlannedTrial]:
    """Plan `trials` trials per (scenario, agent) cell.

    target: directed mode; every trial's prompt names this candidate (decision 0016).

    Prompt x persona combos are dealt so that prompts cycle fastest: every prompt appears
    once before any repeats (so a 5-trial cell sees all 5 phrasings), personas rotate
    between rounds, and every combo appears once before any combo repeats. The full list
    is shuffled with the seed, then agents are interleaved so time-of-day effects don't
    line up with one agent.
    """
    rng = random.Random(seed)
    per_agent: dict[str, list[PlannedTrial]] = {a: [] for a in agents}
    for scenario in scenarios:
        for agent in agents:
            order = _deal([p.id for p in scenario.prompts], list(scenario.personas), rng)
            for i in range(trials):
                prompt_id, persona = order[i % len(order)]
                per_agent[agent].append(
                    PlannedTrial(
                        trial_id=f"{_slug(scenario.id)}-{_slug(agent)}-{i + 1:03d}",
                        scenario_id=scenario.id,
                        prompt_id=prompt_id,
                        persona=persona,
                        agent=agent,
                        index=i + 1,
                        target=target,
                    )
                )
    for lst in per_agent.values():
        rng.shuffle(lst)
    out: list[PlannedTrial] = []
    longest = max((len(v) for v in per_agent.values()), default=0)
    for i in range(longest):
        out.extend(per_agent[a][i] for a in agents if i < len(per_agent[a]))
    return out


# Rows whose usd is not the cost of a whole trial.
_NOT_A_COST = {"skipped", "infra_error", "budget_exceeded"}


@dataclass(frozen=True)
class CellEstimate:
    agent: str
    model: str | None
    scenario_id: str
    trials: int
    per_trial: float
    source: str
    """'measured', 'measured, other scenarios', 'max_usd bound' or 'no model calls'."""
    n_measured: int

    @property
    def total(self) -> float:
        return self.per_trial * self.trials


def _bare(model: str | None) -> str | None:
    return model.split("/", 1)[1] if model and "/" in model else model


def estimate_cost(
    plan: list[PlannedTrial],
    scenarios: dict[str, Scenario],
    history: list[TrialResult],
    models: dict[str, str | None],
) -> list[CellEstimate]:
    """Expected cost per (scenario, agent) cell from recorded LiteLLM spend.

    Uses the mean cost of finished trials with the same agent and model on the same
    scenario; failing that, on any scenario; failing that, the scenario's max_usd (an upper
    bound). Agents without a model (oracle, nop) cost nothing.
    """
    counts: dict[tuple[str, str], int] = {}
    for t in plan:
        counts[(t.scenario_id, t.agent)] = counts.get((t.scenario_id, t.agent), 0) + 1
    usable = [r for r in history if r.outcome not in _NOT_A_COST]
    out: list[CellEstimate] = []
    for (scenario_id, agent), n in counts.items():
        model = _bare(models.get(agent))
        if model is None:
            out.append(CellEstimate(agent, None, scenario_id, n, 0.0, "no model calls", 0))
            continue
        same_model = [r for r in usable if r.agent == agent and _bare(r.model) == model]
        here = [r.usd for r in same_model if r.scenario_id == scenario_id]
        anywhere = [r.usd for r in same_model]
        if here:
            est = CellEstimate(agent, model, scenario_id, n, mean(here), "measured", len(here))
        elif anywhere:
            est = CellEstimate(
                agent,
                model,
                scenario_id,
                n,
                mean(anywhere),
                "measured, other scenarios",
                len(anywhere),
            )
        else:
            cap = scenarios[scenario_id].budget.max_usd
            est = CellEstimate(agent, model, scenario_id, n, cap, "max_usd bound", 0)
        out.append(est)
    return out


def load_history(roots: list[Path]) -> list[TrialResult]:
    """All result rows in results.jsonl files under the given directories, once each."""
    seen: set[tuple[str, str]] = set()
    rows: list[TrialResult] = []
    for root in roots:
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("results.jsonl")):
            for line in f.read_text().splitlines():
                if not line.strip():
                    continue
                r = TrialResult.model_validate_json(line)
                if (r.run_id, r.trial_id) not in seen:
                    seen.add((r.run_id, r.trial_id))
                    rows.append(r)
    return rows


__all__ = ["CellEstimate", "PlannedTrial", "estimate_cost", "expand", "load_history"]
