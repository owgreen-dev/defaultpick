"""M5 acceptance, checked against the recorded library run (traces/golden/m5).

Spec, M5: "at least two reference solutions using different libraries pass the hidden
tests, and the untouched fixture fails them." The recorded rows come from Harbor's oracle
agent (each reference's solve.sh) and nop agent (the untouched fixture), $0, through the
same runner and grader as live trials. Re-record after changing a scenario.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from stackpicks.schemas import load_scenario

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "traces/golden/m5/library-check.jsonl"
SCENARIO_DIRS = sorted(p.parent for p in (ROOT / "scenarios").glob("*/*/scenario.yaml"))


def _rows() -> list[dict[str, object]]:
    return [json.loads(line) for line in RECORD.read_text().splitlines() if line.strip()]


def _for(scenario_id: str) -> list[dict[str, object]]:
    return [r for r in _rows() if r["scenario_id"] == scenario_id]


def test_record_exists_and_cost_nothing() -> None:
    rows = _rows()
    assert rows, "no recorded rows"
    assert {r["agent"] for r in rows} == {"oracle", "nop"}
    assert sum(float(r["usd"]) for r in rows) == 0.0  # type: ignore[arg-type]
    assert all(r["outcome"] != "infra_error" for r in rows)


def test_every_scenario_was_checked() -> None:
    checked = {r["scenario_id"] for r in _rows()}
    expected = {load_scenario(d).id for d in SCENARIO_DIRS}
    assert expected - checked == set(), "scenarios with no recorded check"
    assert checked - expected == set(), "recorded scenarios that no longer exist"


@pytest.mark.parametrize("d", SCENARIO_DIRS, ids=lambda d: f"{d.parent.name}/{d.name}")
def test_scenario_acceptance(d: Path) -> None:
    sc = load_scenario(d)
    rows = _for(sc.id)
    refs = {str(r["solution"]): r for r in rows if r["agent"] == "oracle"}
    nops = [r for r in rows if r["agent"] == "nop"]
    names = [Path(ref).name for ref in sc.reference_solutions]  # "reference/croner" -> "croner"

    assert set(names) <= set(refs), "reference with no recorded oracle trial"
    failing = sorted(name for name in names if refs[name]["tests_passed"] is not True)
    assert failing == [], f"references failing the hidden tests: {failing}"

    libraries = {name for name in names if name != "no-library"}
    assert len(libraries) >= 2, f"fewer than two library references pass: {sorted(libraries)}"

    assert nops, "no recorded nop trial"
    assert all(r["tests_passed"] is False for r in nops), "the untouched fixture passes the tests"
