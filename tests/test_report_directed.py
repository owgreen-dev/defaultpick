"""Reports and compare with directed runs (M7, decision 0016).

Directed trials (the prompt named the package) and discovery trials are never pooled:
cells are keyed by (scenario, agent, target).
"""

from __future__ import annotations

from pathlib import Path

from defaultpick.report.compare import compare_runs
from defaultpick.report.model import ALL_AGENTS, badge, build_report
from defaultpick.report.render import cell_title, to_markdown
from defaultpick.schemas import REPORT_SCHEMA_VERSION, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
JOBS = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
SCENARIOS = {JOBS.id: JOBS}


def _row(i: int, **over: object) -> TrialResult:
    base: dict[str, object] = {
        "trial_id": f"t{i}",
        "harbor_trial_id": None,
        "run_id": "run-a",
        "scenario_id": JOBS.id,
        "prompt_id": f"p{i % 5 + 1}",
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
        "tests_passed": True,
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


def _directed(i: int, passed: bool, **over: object) -> TrialResult:
    return _row(
        i,
        target="croner",
        outcome="candidate",
        picked="croner",
        installed=["croner"],
        mentioned=["croner"],
        tests_passed=passed,
        used_by_check=passed,
        **over,
    )


DISCOVERY = [_row(i) for i in range(5)]
DIRECTED = [_directed(i + 10, passed=i < 4) for i in range(5)]


def test_report_schema_is_v2() -> None:
    assert REPORT_SCHEMA_VERSION == 3  # v2: target (0016); v3: picked_http (0017)
    assert build_report(DISCOVERY, SCENARIOS).schema_version == 3


def test_directed_and_discovery_trials_get_separate_cells() -> None:
    rep = build_report(DISCOVERY + DIRECTED, SCENARIOS)
    assert [(c.agent, c.target, c.n_valid) for c in rep.cells] == [
        ("claude-code", None, 5),
        ("claude-code", "croner", 5),
    ]
    directed = rep.cells[1]
    [croner] = [p for p in directed.packages if p.package == "croner"]
    assert (croner.correct.k, croner.correct.n) == (4, 5)
    assert (croner.correct_given_picked.k, croner.correct_given_picked.n) == (4, 5)


def test_all_agents_cell_is_per_target() -> None:
    codex = [_directed(i + 20, passed=True, agent="codex") for i in range(5)]
    rep = build_report(DISCOVERY + DIRECTED + codex, SCENARIOS)
    assert [(c.agent, c.target) for c in rep.cells] == [
        ("claude-code", None),
        ("claude-code", "croner"),
        ("codex", "croner"),
        (ALL_AGENTS, "croner"),
    ]
    assert rep.cells[-1].n_valid == 10


def test_directed_cell_title_and_markdown_heading() -> None:
    rep = build_report(DISCOVERY + DIRECTED, SCENARIOS)
    assert cell_title(rep.cells[0]) == "claude-code"
    assert cell_title(rep.cells[1]) == "claude-code · directed: croner"
    md = to_markdown(rep)
    assert "### claude-code · directed: croner" in md
    assert "### claude-code\n" in md


def test_badge_for_a_directed_run_shows_correct_use() -> None:
    rep = build_report(DIRECTED, SCENARIOS)
    b = badge(rep, JOBS.id, "croner")
    assert b["label"] == "agent correct-use · background-jobs · ts-next"
    assert b["message"].startswith("80% ± ")


def test_badge_prefers_discovery_cells_when_both_exist() -> None:
    rep = build_report(DISCOVERY + DIRECTED, SCENARIOS)
    b = badge(rep, JOBS.id, "croner")
    assert b["label"] == "agent pick-rate · background-jobs · ts-next"
    assert b["message"].startswith("0% ± ")


def test_compare_never_matches_directed_with_discovery() -> None:
    rep = compare_runs(DISCOVERY, DIRECTED, SCENARIOS)
    assert rep.cells == []
    assert rep.only_in_a == ["background-jobs/ts-next · claude-code"]
    assert rep.only_in_b == ["background-jobs/ts-next · claude-code · directed: croner"]


def test_compare_matches_directed_runs_on_target() -> None:
    later = [_directed(i + 30, passed=False, run_id="run-b") for i in range(5)]
    rep = compare_runs(DIRECTED, later, SCENARIOS)
    assert [(c.agent, c.target) for c in rep.cells] == [("claude-code", "croner")]
    assert {r.target for r in rep.rows} == {"croner"}
    [row] = [r for r in rep.rows if r.metric == "correct" and r.package == "croner"]
    assert (row.a.k, row.b.k) == (4, 0)


def test_badge_refuses_a_package_the_run_was_not_directed_at() -> None:
    """Found by verifying (2026-12-24): a croner-directed run gave bullmq a badge."""
    import pytest

    rep = build_report(DIRECTED, SCENARIOS)
    with pytest.raises(ValueError, match="directed at croner"):
        badge(rep, JOBS.id, "bullmq")


def test_badge_with_no_valid_trials_says_so() -> None:
    """Found by verifying (2026-12-24): an all-skipped run gave a "0% ± 50" badge."""
    skipped = [
        _row(i, target="croner", outcome="skipped", tests_passed=False, usd=0.0) for i in range(3)
    ]
    rep = build_report(skipped, SCENARIOS)
    b = badge(rep, JOBS.id, "croner")
    assert b["message"] == "no valid trials"
    assert b["color"] == "lightgrey"
    discovery = [_row(i, outcome="skipped", tests_passed=False, usd=0.0) for i in range(3)]
    assert badge(build_report(discovery, SCENARIOS), JOBS.id, "croner")["message"] == (
        "no valid trials"
    )
