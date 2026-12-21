"""Planner tests: matrix expansion, balancing, seeding and interleaving."""

from collections import Counter
from itertools import pairwise
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from stackpicks.plan import PlannedTrial, expand
from stackpicks.schemas import load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")


def test_count_and_unique_ids() -> None:
    trials = expand([SCENARIO], ["claude-code", "codex"], trials=5, seed=1)
    assert len(trials) == 10
    assert len({t.trial_id for t in trials}) == 10
    assert all(isinstance(t, PlannedTrial) for t in trials)


def test_trial_ids_are_slug_safe() -> None:
    for t in expand([SCENARIO], ["claude-code"], trials=3, seed=1):
        assert t.trial_id == t.trial_id.lower()
        assert all(ch.isalnum() or ch == "-" for ch in t.trial_id), t.trial_id


def test_same_seed_same_plan_different_seed_different_order() -> None:
    a = expand([SCENARIO], ["claude-code"], trials=12, seed=7)
    b = expand([SCENARIO], ["claude-code"], trials=12, seed=7)
    c = expand([SCENARIO], ["claude-code"], trials=12, seed=8)
    assert a == b
    assert [(t.prompt_id, t.persona) for t in a] != [(t.prompt_id, t.persona) for t in c]


@settings(max_examples=40, deadline=None)
@given(n=st.integers(min_value=1, max_value=40), seed=st.integers(0, 10_000))
def test_prompt_persona_combos_balanced(n: int, seed: int) -> None:
    trials = expand([SCENARIO], ["claude-code"], trials=n, seed=seed)
    counts = Counter((t.prompt_id, t.persona) for t in trials)
    combos = len(SCENARIO.prompts) * len(SCENARIO.personas)
    if n >= combos:
        assert len(counts) == combos
    assert max(counts.values()) - min(counts.values()) <= 1


def test_agents_interleaved() -> None:
    trials = expand([SCENARIO], ["claude-code", "codex", "opencode-v2"], trials=4, seed=3)
    agents = [t.agent for t in trials]
    assert all(a != b for a, b in pairwise(agents))
