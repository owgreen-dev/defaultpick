"""Planner: expands scenario x prompt x persona x agent x trial, seeded and interleaved."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from itertools import product

from stackpicks.schemas import Scenario


@dataclass(frozen=True)
class PlannedTrial:
    trial_id: str
    scenario_id: str
    prompt_id: str
    persona: str
    agent: str
    index: int


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def expand(
    scenarios: list[Scenario], agents: list[str], trials: int, seed: int
) -> list[PlannedTrial]:
    """Plan `trials` trials per (scenario, agent) cell.

    Prompt x persona combos are assigned round-robin over a seeded shuffle, so their
    counts differ by at most one. The full list is shuffled with the seed, then agents
    are interleaved so time-of-day effects don't line up with one agent.
    """
    rng = random.Random(seed)
    per_agent: dict[str, list[PlannedTrial]] = {a: [] for a in agents}
    for scenario in scenarios:
        combos = list(product([p.id for p in scenario.prompts], scenario.personas))
        for agent in agents:
            order = combos[:]
            rng.shuffle(order)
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
                    )
                )
    for lst in per_agent.values():
        rng.shuffle(lst)
    out: list[PlannedTrial] = []
    longest = max((len(v) for v in per_agent.values()), default=0)
    for i in range(longest):
        out.extend(per_agent[a][i] for a in agents if i < len(per_agent[a]))
    return out


__all__ = ["PlannedTrial", "expand"]
