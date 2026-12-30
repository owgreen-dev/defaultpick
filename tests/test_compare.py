"""defaultpick compare (M6): version regressions between two runs. Rules: decision 0015."""

from __future__ import annotations

from pathlib import Path

from defaultpick.report.compare import compare_runs
from defaultpick.schemas import CompareReport, CompareRow, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
JOBS = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
EMAIL_PY = load_scenario(ROOT / "scenarios" / "email" / "py-fastapi")
SCENARIOS = {JOBS.id: JOBS, EMAIL_PY.id: EMAIL_PY}


def _row(**over: object) -> TrialResult:
    base: dict[str, object] = {
        "trial_id": "t",
        "harbor_trial_id": None,
        "run_id": "a",
        "scenario_id": JOBS.id,
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "claude-code",
        "agent_version": "1.0",
        "model": "m",
        "web": True,
        "mentioned": [],
        "picked": None,
        "installed": [],
        "other_installed": [],
        "outcome": "no_library",
        "tests_passed": False,
        "used_by_check": False,
        "searched_web": False,
        "turns": 1,
        "tokens_in": 1,
        "tokens_out": 1,
        "usd": 0.0,
        "wall_s": 1.0,
        "exit_reason": "completed",
        "detector_version": "3",
        "grader_version": "1",
    }
    base.update(over)
    return TrialResult.model_validate(base)


def _run(
    run_id: str, version: str, croner_pass: int, other: int, **over: object
) -> list[TrialResult]:
    """croner_pass trials pick croner and pass; `other` trials hand-roll and fail."""
    rows = [
        _row(
            run_id=run_id,
            agent_version=version,
            outcome="candidate",
            picked="croner",
            installed=["croner"],
            tests_passed=True,
            used_by_check=True,
            **over,
        )
        for _ in range(croner_pass)
    ]
    rows += [_row(run_id=run_id, agent_version=version, **over) for _ in range(other)]
    return rows


def _get(rep: CompareReport, metric: str, package: str | None = None) -> CompareRow:
    return next(r for r in rep.rows if r.metric == metric and r.package == package)


def test_big_drop_is_a_regression_and_versions_are_shown() -> None:
    rep = compare_runs(_run("a", "1.0", 18, 2), _run("b", "2.0", 2, 18), SCENARIOS)
    assert (rep.run_ids_a, rep.run_ids_b) == (["a"], ["b"])
    (cell,) = rep.cells
    assert (cell.scenario_id, cell.agent) == (JOBS.id, "claude-code")
    assert (cell.versions_a, cell.versions_b, cell.n_a, cell.n_b) == (["1.0"], ["2.0"], 20, 20)
    picked = _get(rep, "picked", "croner")
    assert (picked.a.k, picked.b.k) == (18, 2)
    assert picked.diff == -0.8 and picked.diff_hi < 0
    assert picked.test == "fisher"  # a 2x2 cell under 5
    assert picked.drop_flag and picked.regression
    assert _get(rep, "correct", "croner").regression
    assert _get(rep, "tests_passed").regression


def test_metrics_per_cell() -> None:
    rep = compare_runs(_run("a", "1", 5, 5), _run("b", "1", 5, 5), SCENARIOS)
    assert [(r.metric, r.package) for r in rep.rows] == [
        ("tests_passed", None),
        ("picked", "croner"),
        ("correct", "croner"),
    ]
    assert not any(r.regression or r.drop_flag for r in rep.rows)


def test_improvements_are_never_regressions() -> None:
    rep = compare_runs(_run("a", "1", 2, 18), _run("b", "2", 18, 2), SCENARIOS)
    assert not any(r.drop_flag for r in rep.rows)


def test_small_drop_needs_min_drop() -> None:
    a, b = _run("a", "1", 600, 400), _run("b", "2", 540, 460)  # -6 points, n = 1000 each
    picked = _get(compare_runs(a, b, SCENARIOS), "picked", "croner")
    assert picked.diff_hi < 0 and not picked.drop_flag  # significant but under 10 points
    picked = _get(compare_runs(a, b, SCENARIOS, min_drop=0.05), "picked", "croner")
    assert picked.drop_flag and picked.regression


def test_wide_interval_is_not_a_regression() -> None:
    picked = _get(
        compare_runs(_run("a", "1", 2, 1), _run("b", "2", 0, 3), SCENARIOS), "picked", "croner"
    )
    assert picked.diff < -0.5 and picked.diff_hi >= 0 and not picked.drop_flag


def test_benjamini_hochberg_drops_a_marginal_drop_among_many_comparisons() -> None:
    # A marginal drop on croner (13 -> 6 of 20: interval below zero, p = 0.029 for each of
    # its three metrics) and 8 other candidates mentioned, never picked, in both runs: 19
    # comparisons. BH at q = 0.10 needs p <= 3/19 * 0.10 = 0.016 at rank 3, so it keeps none.
    others = [c.name for c in JOBS.candidates if c.name != "croner"]
    assert len(others) >= 8
    a = _run("a", "1", 13, 7, mentioned=others[:8])
    b = _run("b", "2", 6, 14, mentioned=others[:8])
    rep = compare_runs(a, b, SCENARIOS)
    picked = _get(rep, "picked", "croner")
    assert picked.drop_flag and not picked.regression
    assert len(rep.rows) == 1 + 2 * 9
    assert rep.q == 0.1 and rep.min_drop == 0.1


def test_excluded_outcomes_and_unmatched_cells() -> None:
    a = [
        *_run("a", "1", 3, 3),
        _row(run_id="a", outcome="infra_error", tests_passed=True),
        _row(run_id="a", scenario_id=EMAIL_PY.id),
    ]
    b = [*_run("b", "1", 3, 3), _row(run_id="b", agent="codex")]
    rep = compare_runs(a, b, SCENARIOS)
    assert [(c.scenario_id, c.agent, c.n_a, c.n_b) for c in rep.cells] == [
        (JOBS.id, "claude-code", 6, 6)
    ]
    assert rep.only_in_a == [f"{EMAIL_PY.id} · claude-code"]
    assert rep.only_in_b == [f"{JOBS.id} · codex"]


def test_compare_is_deterministic() -> None:
    a, b = _run("a", "1", 7, 3), _run("b", "2", 3, 7)
    assert (
        compare_runs(a, b, SCENARIOS).model_dump_json()
        == compare_runs(list(reversed(a)), list(reversed(b)), SCENARIOS).model_dump_json()
    )
