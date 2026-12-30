"""M2 acceptance: the detectors match every hand label in traces/golden/labels.jsonl.

Each labelled trace is scored through the real pipeline (score_trial). Syft output comes
from recordings (tests/conftest.py), never from Docker.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from defaultpick.run.score import score_trial
from defaultpick.schemas import TrialRecord, load_scenario

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "traces" / "golden" / "labels.jsonl"
ROWS: list[dict[str, Any]] = [json.loads(line) for line in LABELS.read_text().splitlines()]
DETECTOR_FIELDS = ("mentioned", "picked", "installed", "other_installed")
GRADE_FIELDS = ("outcome", "tests_passed", "used_by_check")


def test_twenty_labelled_trajectories() -> None:
    assert len(ROWS) == 20
    assert len({r["id"] for r in ROWS}) == 20
    for r in ROWS:
        assert (ROOT / r["trace"] / "result.json").is_file(), r["trace"]


@pytest.mark.parametrize("label", ROWS, ids=[r["id"] for r in ROWS])
def test_detectors_match_label(label: dict[str, Any], tmp_path: Path) -> None:
    scenario = load_scenario(ROOT / "scenarios" / label["scenario_id"])
    record = TrialRecord.model_validate(
        {
            "trial_id": f"label-{label['id']}",
            "run_id": "labels",
            "scenario_id": scenario.id,
            "prompt_id": "p1",
            "persona": "terse",
            "agent": "labelled",
            "harbor_agent": "labelled",
            "model": None,
            "agent_version": None,
            "web": True,
            "harbor_trial_dir": str(ROOT / label["trace"]),
            "usd": 0.0,
            "attempts": 1,
            "status": "done",
        }
    )
    got = score_trial(record, tmp_path, scenario, ROOT).model_dump()
    for field in DETECTOR_FIELDS:
        want, have = label[field], got[field]
        if isinstance(want, list):
            assert sorted(have) == want, field
        else:
            assert have == want, field
    for field in GRADE_FIELDS:
        if label[field] is not None:
            assert got[field] == label[field], field
