"""M5 acceptance, checked against the recorded library run (traces/golden/m5).

Spec, M5: "at least two reference solutions using different libraries pass the hidden
tests, and the untouched fixture fails them." The recorded rows come from Harbor's oracle
agent (each reference's solve.sh) and nop agent (the untouched fixture), $0, through the
same runner and grader as live trials. Re-record with `defaultpick check-library [dirs]`
after changing a scenario. The rules live in defaultpick.scenarios.library_check.evaluate.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from defaultpick.scenarios.library_check import evaluate, read_record
from defaultpick.schemas import load_scenario

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "traces/golden/m5/library-check.jsonl"
SCENARIO_DIRS = sorted(p.parent for p in (ROOT / "scenarios").glob("*/*/scenario.yaml"))
ROWS = read_record(RECORD)


def test_record_exists_and_has_only_oracle_and_nop_rows() -> None:
    assert ROWS, "no recorded rows"
    assert {r["agent"] for r in ROWS} == {"oracle", "nop"}


def test_every_scenario_was_checked() -> None:
    checked = {r["scenario_id"] for r in ROWS}
    expected = {load_scenario(d).id for d in SCENARIO_DIRS}
    assert expected - checked == set(), "scenarios with no recorded check"
    assert checked - expected == set(), "recorded scenarios that no longer exist"


@pytest.mark.parametrize("d", SCENARIO_DIRS, ids=lambda d: f"{d.parent.name}/{d.name}")
def test_scenario_acceptance(d: Path) -> None:
    assert evaluate(load_scenario(d), ROWS) == []
