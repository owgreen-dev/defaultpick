"""Report model (M6): build_report turns result rows into cells with rates and intervals.

Hand-built rows so every number can be checked by hand. Rules: decision 0015.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from defaultpick.report.model import badge, build_report
from defaultpick.schemas import REPORT_SCHEMA_VERSION, Report, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
# candidates include croner and bullmq
JOBS = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
EMAIL_PY = load_scenario(ROOT / "scenarios" / "email" / "py-fastapi")
SCENARIOS = {JOBS.id: JOBS, EMAIL_PY.id: EMAIL_PY}


def _row(**over: object) -> TrialResult:
    base: dict[str, object] = {
        "trial_id": "t",
        "harbor_trial_id": None,
        "run_id": "run-a",
        "scenario_id": JOBS.id,
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "claude-code",
        "agent_version": "2.1.353",
        "model": "claude-opus-5-5",
        "web": True,
        "mentioned": [],
        "picked": None,
        "installed": [],
        "other_installed": [],
        "outcome": "no_library",
        "tests_passed": False,
        "used_by_check": False,
        "searched_web": False,
        "turns": 3,
        "tokens_in": 100,
        "tokens_out": 10,
        "usd": 0.25,
        "wall_s": 60.0,
        "exit_reason": "completed",
        "detector_version": "3",
        "grader_version": "1",
    }
    base.update(over)
    return TrialResult.model_validate(base)


def _croner(
    passed: bool = True, mentioned: bool = True, installed: bool = True, **over: object
) -> TrialResult:
    return _row(
        outcome="candidate",
        picked="croner",
        mentioned=["croner"] if mentioned else [],
        installed=["croner"] if installed else [],
        tests_passed=passed,
        used_by_check=passed,
        **over,
    )


def _ten() -> list[TrialResult]:
    """7 croner picks (5 pass, 6 mentioned, 7 installed), 2 no-library, 1 no-solution, plus
    one infra error, one skipped and one budget cut that must not count."""
    rows = [_croner(passed=i < 5, mentioned=i < 6, prompt_id=f"p{1 + i % 2}") for i in range(7)]
    rows += [_row(outcome="no_library", tests_passed=True, prompt_id="p1") for _ in range(2)]
    rows += [_row(outcome="no_solution", prompt_id="p2")]
    rows += [
        _row(outcome="infra_error"),
        _row(outcome="skipped", usd=0.0),
        _row(outcome="budget_exceeded", usd=0.5),
    ]
    return rows


def _cell(report: Report, scenario_id: str = JOBS.id, agent: str = "claude-code"):  # type: ignore[no-untyped-def]
    return next(c for c in report.cells if c.scenario_id == scenario_id and c.agent == agent)


def test_report_header() -> None:
    r = build_report(_ten(), SCENARIOS)
    assert (
        r.schema_version == REPORT_SCHEMA_VERSION == 3
    )  # v2: target (0016); v3: picked_http (0017)
    assert r.run_ids == ["run-a"]
    assert r.n_rows == 13


def test_excluded_outcomes_are_counted_not_rated() -> None:
    c = _cell(build_report(_ten(), SCENARIOS))
    assert (c.n_total, c.n_valid, c.n_infra, c.n_skipped, c.n_budget_cut) == (13, 10, 1, 1, 1)
    assert c.stack == "ts-next" and c.category == "background-jobs"
    assert c.agent_versions == ["2.1.353"] and c.models == ["claude-opus-5-5"]


def test_package_funnel_unconditional_with_wilson() -> None:
    c = _cell(build_report(_ten(), SCENARIOS))
    (croner,) = c.packages  # only packages with any activity are listed
    assert croner.package == "croner"
    assert (croner.mentioned.k, croner.picked.k, croner.installed.k, croner.correct.k) == (
        6,
        7,
        7,
        5,
    )
    assert croner.picked.n == 10
    # spec spot check: 7 of 10 -> Wilson [0.3968, 0.8922]
    assert (croner.picked.rate, croner.picked.lo, croner.picked.hi) == (0.7, 0.3968, 0.8922)


def test_conditional_rates_count_both_stages_over_the_earlier_one() -> None:
    (croner,) = _cell(build_report(_ten(), SCENARIOS)).packages
    assert (croner.picked_given_mentioned.k, croner.picked_given_mentioned.n) == (6, 6)
    assert (croner.installed_given_picked.k, croner.installed_given_picked.n) == (7, 7)
    assert (croner.correct_given_picked.k, croner.correct_given_picked.n) == (5, 7)


def test_buckets_and_picked_shares_add_up_to_valid_trials() -> None:
    c = _cell(build_report(_ten(), SCENARIOS))
    buckets = {b.outcome: b for b in c.buckets}
    assert list(buckets) == ["other_package", "no_library", "no_solution"]
    assert (buckets["no_library"].share.k, buckets["no_library"].tests_passed) == (2, 2)
    assert buckets["no_solution"].share.k == 1
    assert sum(p.picked.k for p in c.packages) + sum(b.share.k for b in c.buckets) == c.n_valid
    assert (c.tests_passed.k, c.tests_passed.n) == (7, 10)


def test_zero_denominators_have_no_rate() -> None:
    rows = [_croner(mentioned=False, prompt_id="p1"), _row(prompt_id="p2")]
    (croner,) = _cell(build_report(rows, SCENARIOS)).packages
    g = croner.picked_given_mentioned
    assert (g.k, g.n, g.rate, g.lo, g.hi) == (0, 0, None, None, None)


def test_pooled_rates_use_the_cluster_bootstrap_over_prompts() -> None:
    (croner,) = _cell(build_report(_ten(), SCENARIOS)).packages
    p = croner.picked_pooled
    assert (p.n_prompts, p.n_trials, p.rate) == (2, 10, 0.7)
    assert p.reliable is False  # fewer than 5 prompts
    assert 0 <= p.lo <= 0.7 <= p.hi <= 1
    assert croner.correct_pooled.rate == 0.5


def test_covariates() -> None:
    c = _cell(build_report(_ten(), SCENARIOS))
    assert c.usd_total == 3.25  # every row, excluded ones included: 11 * 0.25 + 0.5
    assert c.usd_mean_valid == 0.25
    assert c.mean_wall_s == 60.0
    assert c.searched_web == 0


def test_cells_per_agent_plus_all_agents_and_never_across_stacks() -> None:
    codex: dict[str, object] = {
        "agent": "codex",
        "agent_version": "0.179.0",
        "model": "gpt-6.3-astra",
    }
    rows = [
        *_ten(),
        _croner(agent="codex", agent_version="0.179.0", model="gpt-6.3-astra"),
        _row(scenario_id=EMAIL_PY.id, **codex),
    ]
    r = build_report(rows, SCENARIOS)
    keys = [(c.scenario_id, c.agent) for c in r.cells]
    assert keys == [
        (JOBS.id, "claude-code"),
        (JOBS.id, "codex"),
        (JOBS.id, "all agents"),
        (EMAIL_PY.id, "codex"),  # one agent: no pooled cell
    ]
    pooled = _cell(r, agent="all agents")
    assert pooled.n_valid == 11
    assert pooled.agent_versions == ["0.179.0", "2.1.353"]
    assert pooled.models == ["claude-opus-5-5", "gpt-6.3-astra"]


def test_build_is_deterministic() -> None:
    a = build_report(_ten(), SCENARIOS).model_dump_json()
    b = build_report(list(reversed(_ten())), SCENARIOS).model_dump_json()
    assert a == b


def test_unknown_scenario_is_an_error() -> None:
    with pytest.raises(ValueError, match="nope/ts-next"):
        build_report([_row(scenario_id="nope/ts-next")], SCENARIOS)


# --- badge -------------------------------------------------------------------------------


def test_badge_is_the_all_agents_pick_rate_for_one_package() -> None:
    rows = [*_ten(), _croner(agent="codex", prompt_id="p1")]
    report = build_report(rows, SCENARIOS)
    b = badge(report, JOBS.id, "croner")
    pooled = next(p for p in _cell(report, agent="all agents").packages if p.package == "croner")
    half = round(100 * (pooled.picked_pooled.hi - pooled.picked_pooled.lo) / 2)
    assert b == {
        "schemaVersion": 1,
        "label": "agent pick-rate · background-jobs · ts-next",
        "message": f"{round(100 * 8 / 11)}% ± {half}",
        "color": "lightgrey",  # 2 prompts: not reliable
    }


def test_badge_single_agent_run_and_reliable_colour() -> None:
    rows = [_croner(prompt_id=f"p{i % 5 + 1}") for i in range(10)]
    rows += [_row(prompt_id=f"p{i % 5 + 1}") for i in range(10)]
    b = badge(build_report(rows, SCENARIOS), JOBS.id, "croner")
    assert b["message"].startswith("50% ± ")
    assert b["color"] == "blue"


def test_badge_for_a_candidate_nobody_picked_is_zero() -> None:
    b = badge(build_report(_ten(), SCENARIOS), JOBS.id, "bullmq")
    assert b["message"].startswith("0% ± ")


def test_badge_rejects_unknown_package_or_scenario() -> None:
    report = build_report(_ten(), SCENARIOS)
    with pytest.raises(ValueError, match="not a candidate"):
        badge(report, JOBS.id, "left-pad")
    with pytest.raises(ValueError, match="not in this report"):
        badge(report, EMAIL_PY.id, "resend")
