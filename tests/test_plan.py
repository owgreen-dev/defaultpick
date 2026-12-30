"""Planner tests: matrix expansion, balancing, seeding and interleaving."""

from collections import Counter
from itertools import pairwise
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from defaultpick.plan import PlannedTrial, estimate_cost, expand, load_history
from defaultpick.schemas import TrialResult, load_scenario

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


@settings(max_examples=40, deadline=None)
@given(n=st.integers(min_value=1, max_value=40), seed=st.integers(0, 10_000))
def test_prompts_cycle_before_repeating(n: int, seed: int) -> None:
    """Small CI runs (M7) need every phrasing: prompt counts differ by at most one."""
    trials = expand([SCENARIO], ["claude-code"], trials=n, seed=seed)
    prompts = Counter(t.prompt_id for t in trials)
    personas = Counter(t.persona for t in trials)
    if n >= len(SCENARIO.prompts):
        assert len(prompts) == len(SCENARIO.prompts)
    assert max(prompts.values()) - min(prompts.values()) <= 1
    if n >= len(SCENARIO.personas):
        assert len(personas) == len(SCENARIO.personas)
    assert max(personas.values()) - min(personas.values()) <= 1


def test_agents_interleaved() -> None:
    trials = expand([SCENARIO], ["claude-code", "codex", "opencode-v2"], trials=4, seed=3)
    agents = [t.agent for t in trials]
    assert all(a != b for a, b in pairwise(agents))


# --- dry-run cost estimates from recorded spend (M4) ---------------------------------------


GOLDEN_ROWS = ROOT / "traces" / "golden" / "m1" / "acceptance-opus" / "results.jsonl"


def _row(
    agent: str,
    model: str | None,
    usd: float,
    outcome: str = "no_library",
    scenario_id: str = SCENARIO.id,
    trial_id: str = "t",
) -> TrialResult:
    base = TrialResult.model_validate_json(GOLDEN_ROWS.read_text().splitlines()[0])
    return base.model_copy(
        update={
            "agent": agent,
            "model": model,
            "usd": usd,
            "outcome": outcome,
            "scenario_id": scenario_id,
            "trial_id": trial_id,
        }
    )


MODELS = {
    "claude-code": "anthropic/claude-opus-5-5",
    "codex": "openai/gpt-6.3-astra",
    "oracle": None,
}


def test_estimate_uses_measured_mean_for_same_agent_model_scenario() -> None:
    plan = expand([SCENARIO], ["claude-code"], trials=10, seed=1)
    history = [_row("claude-code", "claude-opus-5-5", u) for u in (0.10, 0.20, 0.30)]
    [cell] = estimate_cost(plan, {SCENARIO.id: SCENARIO}, history, MODELS)
    assert cell.agent == "claude-code"
    assert cell.trials == 10
    assert cell.per_trial == pytest.approx(0.20)
    assert cell.total == pytest.approx(2.0)
    assert cell.source == "measured"
    assert cell.n_measured == 3


def test_estimate_ignores_rows_that_are_not_real_costs() -> None:
    plan = expand([SCENARIO], ["claude-code"], trials=2, seed=1)
    history = [
        _row("claude-code", "claude-opus-5-5", 0.20),
        _row("claude-code", "claude-opus-5-5", 0.0, outcome="skipped"),
        _row("claude-code", "claude-opus-5-5", 0.05, outcome="budget_exceeded"),
        _row("claude-code", "claude-opus-5-5", 9.0, outcome="infra_error"),
        _row("claude-code", "claude-haiku-5-5", 0.01),  # other model
    ]
    [cell] = estimate_cost(plan, {SCENARIO.id: SCENARIO}, history, MODELS)
    assert cell.per_trial == pytest.approx(0.20)
    assert cell.n_measured == 1


def test_estimate_falls_back_to_other_scenarios_then_max_usd() -> None:
    plan = expand([SCENARIO], ["claude-code", "codex", "oracle"], trials=4, seed=1)
    history = [_row("claude-code", "claude-opus-5-5", 0.4, scenario_id="other/py")]
    cells = {c.agent: c for c in estimate_cost(plan, {SCENARIO.id: SCENARIO}, history, MODELS)}
    assert cells["claude-code"].source == "measured, other scenarios"
    assert cells["claude-code"].per_trial == pytest.approx(0.4)
    assert cells["codex"].source == "max_usd bound"
    assert cells["codex"].per_trial == pytest.approx(SCENARIO.budget.max_usd)
    assert cells["oracle"].source == "no model calls"
    assert cells["oracle"].total == 0.0


def test_load_history_reads_results_under_roots(tmp_path: Path) -> None:
    rows = load_history([GOLDEN_ROWS.parent, tmp_path / "missing"])
    assert len(rows) == 5
    assert all(r.agent == "claude-code" for r in rows)
