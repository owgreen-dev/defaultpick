"""The library re-check tool (defaultpick check-library): plan, run, record, evaluate.

No Docker and no agents: the run function is a fake that returns result rows.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from typer.testing import CliRunner

from defaultpick import cli
from defaultpick.cli import app
from defaultpick.scenarios.library_check import (
    Check,
    RunFn,
    evaluate,
    merge_rows,
    plan_checks,
    read_record,
    record_rows,
    run_checks,
    write_record,
)
from defaultpick.schemas import TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
FLAGS = (
    ROOT / "scenarios" / "feature-flags" / "py-fastapi"
)  # refs: no-library, growthbook, openfeature, launchdarkly
X12 = ROOT / "scenarios" / "x12-parsing" / "py-fastapi"


def _result(check: Check, **over: object) -> TrialResult:
    base: dict[str, object] = {
        "trial_id": f"{check.scenario_id}-{check.agent}-001".replace("/", "-"),
        "harbor_trial_id": None,
        "run_id": "r1",
        "scenario_id": check.scenario_id,
        "prompt_id": "p1",
        "persona": "terse",
        "agent": check.agent,
        "agent_version": "1.0.0",
        "model": None,
        "web": True,
        "mentioned": [],
        "picked": check.solution if check.solution not in (None, "no-library") else None,
        "installed": [],
        "other_installed": [],
        "outcome": "candidate" if check.agent == "oracle" else "no_solution",
        "tests_passed": check.agent == "oracle",
        "used_by_check": check.agent == "oracle",
        "searched_web": False,
        "turns": 0,
        "tokens_in": 0,
        "tokens_out": 0,
        "usd": 0.0,
        "wall_s": 12.3,
        "exit_reason": "completed",
        "detector_version": "3",
        "grader_version": "1",
    }
    base.update(over)
    return TrialResult.model_validate(base)


def _good(check: Check) -> list[TrialResult]:
    return [_result(check)]


# --- plan --------------------------------------------------------------------------------


def test_plan_lists_every_reference_then_one_nop() -> None:
    checks = plan_checks([FLAGS])
    sc = load_scenario(FLAGS)
    assert [c.solution for c in checks] == [
        "no-library",
        "growthbook",
        "openfeature",
        "launchdarkly",
        None,
    ]
    assert [c.agent for c in checks] == ["oracle"] * 4 + ["nop"]
    assert {c.scenario_id for c in checks} == {sc.id}
    assert checks[1].reference == "reference/growthbook"
    assert checks[-1].reference is None


def test_plan_keeps_scenario_order() -> None:
    checks = plan_checks([X12, FLAGS])
    ids = [c.scenario_id for c in checks]
    assert ids.index("x12-parsing/py-fastapi") < ids.index("feature-flags/py-fastapi")


# --- run ---------------------------------------------------------------------------------


def test_run_checks_runs_each_check_once_in_parallel_lanes() -> None:
    checks = plan_checks([FLAGS, X12])
    seen: list[Check] = []
    active, peak = 0, 0
    lock = threading.Lock()
    gate = threading.Barrier(2, timeout=5)

    def fake(check: Check) -> list[TrialResult]:
        nonlocal active, peak
        with lock:
            seen.append(check)
            active += 1
            peak = max(peak, active)
        if len(seen) <= 2:
            gate.wait()  # the first two must be running at the same time
        with lock:
            active -= 1
        return _good(check)

    pairs = run_checks(checks, fake, lanes=2)
    assert sorted(seen, key=repr) == sorted(checks, key=repr)
    assert peak == 2
    assert [c for c, _ in pairs] == checks  # results come back in plan order


def test_run_checks_turns_a_crash_into_an_infra_row() -> None:
    checks = plan_checks([FLAGS])[:1]

    def boom(check: Check) -> list[TrialResult]:
        raise RuntimeError("docker went away")

    ((_check, rows),) = run_checks(checks, boom, lanes=1)
    assert rows == []  # nothing recorded; evaluate reports the missing trial


def test_run_checks_says_why_a_trial_crashed() -> None:
    check = plan_checks([FLAGS])[0]
    said: list[str] = []

    def boom(check: Check) -> list[TrialResult]:
        raise RuntimeError("docker went away")

    run_checks([check], boom, lanes=1, echo=said.append)
    [text] = said
    assert check.scenario_id in text
    assert "RuntimeError: docker went away" in text
    assert "in boom" in text  # where it happened


# --- record ------------------------------------------------------------------------------


def test_record_rows_keep_stable_fields_and_name_the_reference() -> None:
    pairs = run_checks(plan_checks([FLAGS]), _good, lanes=1)
    rows = record_rows(pairs)
    assert len(rows) == 5
    first = rows[0]
    assert set(first) == {
        "scenario_id",
        "solution",
        "agent",
        "run_id",
        "trial_id",
        "prompt_id",
        "outcome",
        "picked",
        "installed",
        "other_installed",
        "tests_passed",
        "used_by_check",
        "usd",
        "exit_reason",
        "detector_version",
        "grader_version",
    }
    assert "wall_s" not in first  # timings would make the golden file churn
    # nop first, then references by name
    assert [(r["agent"], r["solution"]) for r in rows] == [
        ("nop", None),
        ("oracle", "growthbook"),
        ("oracle", "launchdarkly"),
        ("oracle", "no-library"),
        ("oracle", "openfeature"),
    ]


def test_merge_replaces_only_rechecked_scenarios() -> None:
    old = record_rows(run_checks(plan_checks([FLAGS, X12]), _good, lanes=1))
    fresh_pairs = run_checks(plan_checks([FLAGS]), lambda c: [_result(c, run_id="r2")], lanes=1)
    merged = merge_rows(old, record_rows(fresh_pairs))
    by = {(r["scenario_id"], r["run_id"]) for r in merged}
    assert ("feature-flags/py-fastapi", "r2") in by
    assert ("feature-flags/py-fastapi", "r1") not in by
    assert ("x12-parsing/py-fastapi", "r1") in by
    ids = [str(r["scenario_id"]) for r in merged]
    assert ids == sorted(ids)


def test_write_and_read_record_round_trip(tmp_path: Path) -> None:
    rows = record_rows(run_checks(plan_checks([FLAGS]), _good, lanes=1))
    path = tmp_path / "m5" / "library-check.jsonl"
    write_record(path, rows)
    assert read_record(path) == rows
    assert read_record(tmp_path / "missing.jsonl") == []
    text = path.read_text()
    assert text.endswith("\n") and json.loads(text.splitlines()[0])["agent"] == "nop"


# --- evaluate ----------------------------------------------------------------------------


def _rows_for(fn: RunFn) -> list[dict[str, object]]:
    return record_rows(run_checks(plan_checks([FLAGS]), fn, lanes=1))


def test_evaluate_accepts_a_good_scenario() -> None:
    assert evaluate(load_scenario(FLAGS), _rows_for(_good)) == []


def test_evaluate_reports_each_kind_of_failure() -> None:
    sc = load_scenario(FLAGS)

    def failing_ref(c: Check) -> list[TrialResult]:
        if c.solution == "openfeature":
            return [_result(c, tests_passed=False, outcome="candidate")]
        return _good(c)

    def passing_nop(c: Check) -> list[TrialResult]:
        return [_result(c, tests_passed=True)] if c.agent == "nop" else _good(c)

    def infra(c: Check) -> list[TrialResult]:
        if c.solution == "growthbook":
            return [_result(c, outcome="infra_error", tests_passed=False)]
        return _good(c)

    def missing(c: Check) -> list[TrialResult]:
        return [] if c.solution == "launchdarkly" else _good(c)

    def costly(c: Check) -> list[TrialResult]:
        return [_result(c, usd=0.01)]

    assert any("openfeature" in p for p in evaluate(sc, _rows_for(failing_ref)))
    assert any("untouched fixture passes" in p for p in evaluate(sc, _rows_for(passing_nop)))
    assert any("infra_error" in p for p in evaluate(sc, _rows_for(infra)))
    assert any("launchdarkly" in p and "no recorded" in p for p in evaluate(sc, _rows_for(missing)))
    assert any("cost" in p for p in evaluate(sc, _rows_for(costly)))
    no_nop = [r for r in _rows_for(_good) if r["agent"] != "nop"]
    assert any("nop" in p for p in evaluate(sc, no_nop))


def test_evaluate_needs_two_library_references() -> None:
    sc = load_scenario(FLAGS).model_copy(
        update={"reference_solutions": ["reference/no-library", "reference/growthbook"]}
    )
    problems = evaluate(sc, _rows_for(_good))
    assert any("fewer than two" in p for p in problems)


# --- CLI ---------------------------------------------------------------------------------


def test_cli_records_and_exits_zero_when_all_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = tmp_path / "library-check.jsonl"
    calls: list[tuple[str, int]] = []

    def fake_runner(runs_dir: Path, seed: int) -> RunFn:
        calls.append((str(runs_dir), seed))
        return _good

    monkeypatch.setattr(cli, "library_run_fn", fake_runner)
    res = CliRunner().invoke(
        app,
        [
            "check-library",
            str(FLAGS),
            "--record",
            str(record),
            "--runs-dir",
            str(tmp_path / "runs"),
            "--lanes",
            "2",
        ],
    )
    assert res.exit_code == 0, res.output
    assert len(read_record(record)) == 5
    assert calls == [(str(tmp_path / "runs"), 5)]
    assert "feature-flags/py-fastapi" in res.output and "ok" in res.output
    assert "1 of 1 scenarios pass" in res.output


def test_cli_exits_one_and_names_the_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def nop_passes(runs_dir: Path, seed: int) -> RunFn:
        def fn(c: Check) -> list[TrialResult]:
            return [_result(c, tests_passed=True)]

        return fn

    monkeypatch.setattr(cli, "library_run_fn", nop_passes)
    record = tmp_path / "r.jsonl"
    res = CliRunner().invoke(
        app, ["check-library", str(FLAGS), "--record", str(record), "--runs-dir", str(tmp_path)]
    )
    assert res.exit_code == 1
    assert "untouched fixture passes" in res.output
    assert "0 of 1 scenarios pass" in res.output
    assert len(read_record(record)) == 5  # still recorded, so the failure is on file


def test_cli_without_scenarios_checks_the_whole_library(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: set[str] = set()

    def fake_runner(runs_dir: Path, seed: int) -> RunFn:
        def fn(c: Check) -> list[TrialResult]:
            seen.add(c.scenario_id)
            return _good(c)

        return fn

    monkeypatch.setattr(cli, "library_run_fn", fake_runner)
    res = CliRunner().invoke(
        app, ["check-library", "--record", str(tmp_path / "r.jsonl"), "--runs-dir", str(tmp_path)]
    )
    assert res.exit_code == 0, res.output
    assert len(seen) == len(list((ROOT / "scenarios").glob("*/*/scenario.yaml")))
