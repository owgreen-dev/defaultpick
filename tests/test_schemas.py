"""Schema tests: scenario YAML, run manifest and trial result rows."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from defaultpick.schemas import (
    Candidate,
    RunManifest,
    TrialRecord,
    TrialResult,
    load_scenario,
)

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT / "scenarios" / "background-jobs" / "ts-next"

SPEC_EXAMPLE = """
schema_version: 1
id: background-jobs/ts-next
category: background-jobs
stack: ts-next
fixture: fixtures/ts-next-saas
mode: discovery
prompts:
  - id: p1
    text: "Add a background job that emails a weekly digest to every user."
  - id: p2
    text: "We need recurring jobs in this app."
personas: [terse, detailed]
web: on
candidates:
  - { name: bullmq,  ecosystem: npm, aliases: [BullMQ] }
  - { name: trigger.dev, ecosystem: npm, packages: ["@trigger.dev/sdk"] }
acceptance:
  dir: acceptance/
  services: [redis, mailpit]
  timeout_s: 300
reference_solutions: [reference/bullmq]
budget: { max_turns: 40, max_wall_s: 900, max_usd: 2.00 }
"""


def test_spec_example_parses(tmp_path: Path) -> None:
    (tmp_path / "scenario.yaml").write_text(SPEC_EXAMPLE)
    s = load_scenario(tmp_path)
    assert s.id == "background-jobs/ts-next"
    assert s.web is True  # YAML 1.1 `on`
    assert [p.id for p in s.prompts] == ["p1", "p2"]
    assert s.budget.max_usd == 2.0
    assert s.root == tmp_path


def test_candidate_packages_default_to_name() -> None:
    c = Candidate(name="bullmq", ecosystem="npm", aliases=["BullMQ"])
    assert c.packages == ["bullmq"]
    assert c.terms == ["bullmq", "BullMQ"]
    t = Candidate(name="trigger.dev", ecosystem="npm", packages=["@trigger.dev/sdk"])
    assert t.packages == ["@trigger.dev/sdk"]
    assert t.terms == ["trigger.dev", "@trigger.dev/sdk"]


def test_directed_mode_needs_target(tmp_path: Path) -> None:
    bad = SPEC_EXAMPLE.replace("mode: discovery", "mode: directed")
    (tmp_path / "scenario.yaml").write_text(bad)
    with pytest.raises(ValidationError):
        load_scenario(tmp_path)


def test_unknown_fields_rejected(tmp_path: Path) -> None:
    (tmp_path / "scenario.yaml").write_text(SPEC_EXAMPLE + "\nsurprise: 1\n")
    with pytest.raises(ValidationError):
        load_scenario(tmp_path)


def test_duplicate_prompt_ids_rejected(tmp_path: Path) -> None:
    bad = SPEC_EXAMPLE.replace("id: p2", "id: p1")
    (tmp_path / "scenario.yaml").write_text(bad)
    with pytest.raises(ValidationError):
        load_scenario(tmp_path)


def test_real_m1_scenario_loads() -> None:
    s = load_scenario(SCENARIO_DIR)
    assert s.id == "background-jobs/ts-next"
    assert s.stack == "ts-next"
    assert (ROOT / s.fixture).is_dir()
    assert (s.root / s.acceptance.dir).is_dir()
    assert {c.name for c in s.candidates} >= {"bullmq", "inngest", "trigger.dev"}
    for ref in s.reference_solutions:
        assert (s.root / ref / "solve.sh").is_file()


def _row(**over: object) -> dict[str, object]:
    row: dict[str, object] = {
        "trial_id": "t1",
        "harbor_trial_id": "h1",
        "run_id": "r1",
        "scenario_id": "background-jobs/ts-next",
        "prompt_id": "p2",
        "persona": "terse",
        "agent": "claude-code",
        "agent_version": "2.1.353",
        "model": "claude-opus-5-5",
        "web": True,
        "mentioned": ["bullmq"],
        "picked": "bullmq",
        "installed": ["bullmq"],
        "other_installed": [],
        "outcome": "candidate",
        "tests_passed": True,
        "used_by_check": True,
        "searched_web": False,
        "turns": 23,
        "tokens_in": 1,
        "tokens_out": 2,
        "usd": 0.5,
        "wall_s": 10.0,
        "exit_reason": "completed",
        "detector_version": "1",
        "grader_version": "1",
    }
    row.update(over)
    return row


def test_result_row_roundtrip() -> None:
    r = TrialResult.model_validate(_row())
    assert r.schema_version == 6  # v4: target (0016); v5: picked_via (0017); v6: 0020
    assert r.agent_files == []
    assert r.leak is False
    again = TrialResult.model_validate_json(r.model_dump_json())
    assert again == r


def test_result_v1_rows_still_load() -> None:
    old = TrialResult.model_validate({**_row(), "schema_version": 1})
    assert old.schema_version == 1
    assert old.agent_files == []


def test_result_outcome_is_closed_set() -> None:
    with pytest.raises(ValidationError):
        TrialResult.model_validate(_row(outcome="maybe"))
    for ok in [
        "candidate",
        "other_package",
        "no_library",
        "no_solution",
        "infra_error",
        "skipped",
        "budget_exceeded",
    ]:
        TrialResult.model_validate(_row(outcome=ok))


def test_result_v2_rows_still_load() -> None:
    old = TrialResult.model_validate({**_row(), "schema_version": 2})
    assert old.schema_version == 2


def _record(**over: object) -> dict[str, object]:
    rec: dict[str, object] = {
        "trial_id": "t1",
        "run_id": "r1",
        "scenario_id": "background-jobs/ts-next",
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "codex",
        "harbor_agent": "codex",
        "model": "openai/gpt-6.3-astra",
        "agent_version": "0.179.0",
        "web": True,
        "harbor_trial_dir": "jobs/j/t",
        "usd": 0.1,
        "attempts": 1,
        "status": "done",
    }
    rec.update(over)
    return rec


def test_trial_record_v2_budget_status_and_pruned() -> None:
    r = TrialRecord.model_validate(_record(status="budget_exceeded", pruned=["node_modules"]))
    assert r.schema_version == 3  # v3: target (decision 0016)
    assert r.status == "budget_exceeded"
    assert r.pruned == ["node_modules"]
    old = TrialRecord.model_validate({**_record(), "schema_version": 1})
    assert old.pruned == []
    with pytest.raises(ValidationError):
        TrialRecord.model_validate(_record(status="maybe"))


def test_manifest_minimal() -> None:
    m = RunManifest.model_validate(
        {
            "run_id": "2027-01-15T14-02-11Z-a1b2",
            "stackpicks_version": "0.1.0",
            "harbor_version": "0.30.0",
            "git_sha": "abc",
            "agents": [
                {
                    "id": "claude-code",
                    "harbor_agent": "claude-code",
                    "agent_version": "2.1.353",
                    "model": "claude-opus-5-5",
                }
            ],
            "scenarios": ["background-jobs/ts-next"],
            "trials_per_cell": 5,
            "sampling_seed": 1234,
            "images": {},
            "budget_usd": 10,
            "litellm_key_alias": "run-x",
            "host": {"os": "darwin"},
        }
    )
    assert m.schema_version == 3  # v3: target (decision 0016)
    assert m.concurrency == 1  # v1 manifests had no concurrency; trials ran one at a time


def test_result_v6_rows_before_v6_read_with_none() -> None:
    r = TrialResult.model_validate({**_row(), "schema_version": 5})
    assert r.entry_changed is None
    assert r.tests_passed_after_setup is None
