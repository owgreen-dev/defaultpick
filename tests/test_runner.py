"""Runner tests with a fake `harbor` binary and a fake LiteLLM proxy (no Docker, no agents)."""

import json
import os
import shutil
from pathlib import Path
from types import TracebackType
from typing import ClassVar

import pytest

from stackpicks.run.runner import (
    AGENTS,
    build_harbor_cmd,
    child_env,
    rescore,
    run,
    trial_allowed,
)
from stackpicks.schemas import RunManifest, TrialRecord, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT / "scenarios" / "background-jobs" / "ts-next"
SCENARIO = load_scenario(SCENARIO_DIR)
GOLDEN_M1 = ROOT / "traces" / "golden" / "m1"


def _calls(tmp_path: Path) -> list[dict[str, list[str]]]:
    return [json.loads(x) for x in (tmp_path / "harbor-calls.jsonl").read_text().splitlines()]


class FakeProxy:
    """Spend goes up by `per_trial` every time a trial finishes (each key_spend after a run)."""

    instances: ClassVar[list["FakeProxy"]] = []

    def __init__(self, project: str, per_trial: float = 0.5) -> None:
        self.project = project
        self.per_trial = per_trial
        self.spend = 0.0
        self.minted: list[tuple[str, float]] = []
        self.entered = False
        self.exited = False
        self.reads = 0
        FakeProxy.instances.append(self)

    base_url = "http://host.docker.internal:4000"

    def __enter__(self) -> "FakeProxy":
        self.entered = True
        return self

    def __exit__(
        self,
        et: type[BaseException] | None,
        ev: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.exited = True

    def mint_key(self, alias: str, max_budget: float) -> str:
        self.minted.append((alias, max_budget))
        return "sk-virtual-test"

    def key_spend(self, key: str) -> float:
        # spend = per_trial x number of harbor runs so far
        self.reads += 1
        log = Path(os.environ["FAKE_HARBOR_LOG"])
        n = len(log.read_text().splitlines()) if log.is_file() else 0
        return round(self.per_trial * n, 6)


def _results(run_dir: Path) -> list[TrialResult]:
    lines = (run_dir / "results.jsonl").read_text().splitlines()
    return [TrialResult.model_validate_json(x) for x in lines]


def test_trial_allowed() -> None:
    assert trial_allowed(remaining=10.0, costs=[], max_usd=2.0) is True
    assert trial_allowed(remaining=1.0, costs=[], max_usd=2.0) is False
    assert trial_allowed(remaining=1.0, costs=[0.4, 0.6], max_usd=2.0) is True
    assert trial_allowed(remaining=0.3, costs=[0.4, 0.6], max_usd=2.0) is False


def test_child_env_strips_vendor_keys() -> None:
    env = child_env(
        {"ANTHROPIC_API_KEY": "x", "OPENAI_API_KEY": "y", "PATH": "/bin", "HOME": "/h"},
        vkey="sk-v",
    )
    assert "ANTHROPIC_API_KEY" not in env
    assert "OPENAI_API_KEY" not in env
    assert env["SP_VKEY"] == "sk-v"
    assert env["HARBOR_TELEMETRY"] == "off"
    assert env["PATH"] == "/bin"


def test_build_harbor_cmd_claude_code(tmp_path: Path) -> None:
    cmd = build_harbor_cmd(
        harbor_bin=Path("harbor"),
        task_dir=tmp_path / "task",
        jobs_dir=tmp_path / "jobs",
        job_name="j1",
        profile=AGENTS["claude-code"],
        scenario=SCENARIO,
        max_usd=1.5,
        base_url="http://host.docker.internal:4000",
        model=None,
    )
    s = " ".join(cmd)
    assert cmd[:2] == ["harbor", "run"]
    assert "-a claude-code" in s
    assert "-m anthropic/claude-opus-5-5" in s
    assert "--ak version=2.1.353" in s
    assert "--ak max_turns=40" in s
    assert "--ak max_budget_usd=1.5" in s
    assert "--ak disable_web_search=false" in s  # scenario has web: on
    assert "--base-url http://host.docker.internal:4000" in s
    assert "--api-key-name SP_VKEY" in s
    assert "--atif-version 2" in s
    assert "-n 1" in s


def test_build_harbor_cmd_model_override_and_oracle(tmp_path: Path) -> None:
    cmd = build_harbor_cmd(
        Path("harbor"),
        tmp_path,
        tmp_path,
        "j",
        AGENTS["claude-code"],
        SCENARIO,
        1.0,
        "http://x:4000",
        model="anthropic/claude-haiku-5-5",
    )
    assert "anthropic/claude-haiku-5-5" in cmd
    oracle = build_harbor_cmd(
        Path("harbor"), tmp_path, tmp_path, "j", AGENTS["oracle"], SCENARIO, 0, None, None
    )
    assert "--base-url" not in oracle
    assert "-m" not in oracle


def test_live_agent_needs_budget_and_key(tmp_path: Path, fake_harbor: Path) -> None:
    with pytest.raises(ValueError, match="budget"):
        run(
            [SCENARIO_DIR],
            ["claude-code"],
            1,
            None,
            1,
            tmp_path / "runs",
            ROOT,
            harbor_bin=fake_harbor,
            env={"ANTHROPIC_API_KEY": "k"},
        )
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        run(
            [SCENARIO_DIR],
            ["claude-code"],
            1,
            5.0,
            1,
            tmp_path / "runs",
            ROOT,
            harbor_bin=fake_harbor,
            env={},
        )


def test_oracle_run_end_to_end_and_rescore(tmp_path: Path, fake_harbor: Path) -> None:
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        2,
        None,
        42,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
    )
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    assert manifest.trials_per_cell == 2
    assert manifest.sampling_seed == 42
    assert manifest.budget_usd is None
    rows = _results(run_dir)
    assert len(rows) == 2
    assert {r.outcome for r in rows} == {"candidate"}
    assert all(r.picked == "bullmq" and r.tests_passed for r in rows)
    assert len(list((run_dir / "trials").glob("*.json"))) == 2
    assert len(list((run_dir / "tasks").iterdir())) == 2

    again, mismatches = rescore(run_dir, ROOT)
    assert mismatches == 0
    assert again == rows
    assert (run_dir / "results.rescored.jsonl").is_file()
    # rescoring never calls harbor
    assert len(_calls(tmp_path)) == 2


def test_rescore_detects_changes(tmp_path: Path, fake_harbor: Path) -> None:
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        1,
        None,
        1,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
    )
    rec_file = next((run_dir / "trials").glob("*.json"))
    rec = TrialRecord.model_validate_json(rec_file.read_text())
    rec_file.write_text(rec.model_copy(update={"usd": 9.99}).model_dump_json())
    _, mismatches = rescore(run_dir, ROOT)
    assert mismatches == 1


def test_claude_code_run_with_proxy(tmp_path: Path, fake_harbor: Path) -> None:
    FakeProxy.instances.clear()
    env = {**os.environ, "ANTHROPIC_API_KEY": "sk-real-secret"}
    run_dir = run(
        [SCENARIO_DIR],
        ["claude-code"],
        3,
        10.0,
        7,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=env,
        proxy_factory=FakeProxy,
        settle_s=0,
    )
    proxy = FakeProxy.instances[-1]
    assert proxy.entered and proxy.exited
    assert proxy.minted and proxy.minted[0][1] == 10.0
    calls = _calls(tmp_path)
    assert len(calls) == 3
    for c in calls:
        assert "ANTHROPIC_API_KEY" not in c["env_keys"]
        assert "SP_VKEY" in c["env_keys"]
        assert "--base-url" in c["argv"]
    rows = _results(run_dir)
    assert [r.usd for r in rows] == [0.5, 0.5, 0.5]
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["litellm_key_alias"].startswith("run-")
    assert "sk-real-secret" not in json.dumps(manifest)
    for f in run_dir.rglob("*"):
        if f.is_file() and f.stat().st_size < 2_000_000:
            assert "sk-real-secret" not in f.read_text(errors="ignore"), f
            assert "sk-virtual-test" not in f.read_text(errors="ignore"), f


def test_budget_stops_scheduling(tmp_path: Path, fake_harbor: Path) -> None:
    def expensive(project: str) -> FakeProxy:
        return FakeProxy(project, per_trial=1.6)

    env = {**os.environ, "ANTHROPIC_API_KEY": "k"}
    run_dir = run(
        [SCENARIO_DIR],
        ["claude-code"],
        5,
        4.0,
        7,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=env,
        proxy_factory=expensive,
        settle_s=0,
    )
    outcomes = [r.outcome for r in _results(run_dir)]
    assert len(outcomes) == 5
    assert outcomes.count("skipped") >= 3  # after $3.20 spent, $0.80 < $1.60 average
    assert len(_calls(tmp_path)) == 5 - outcomes.count("skipped")


def test_infra_error_is_retried(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_HARBOR_FAIL_FIRST", "1")
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        1,
        None,
        1,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
    )
    rows = _results(run_dir)
    assert rows[0].outcome == "candidate"
    rec = TrialRecord.model_validate_json(next((run_dir / "trials").glob("*.json")).read_text())
    assert rec.attempts == 2
    assert len(_calls(tmp_path)) == 2


def test_rescore_recorded_acceptance_run(tmp_path: Path) -> None:
    """M1 acceptance, offline: the recorded 5-trial Opus run rescores to identical rows."""
    run_dir = tmp_path / "acceptance-opus"
    shutil.copytree(GOLDEN_M1 / "acceptance-opus", run_dir)
    rows, mismatches = rescore(run_dir, ROOT)
    assert len(rows) == 5
    assert mismatches == 0
    assert all(r.agent == "claude-code" and r.model == "claude-opus-5-5" for r in rows)
    assert all(not r.leak for r in rows)


def test_v2_rescore_changes_only_detector_fields() -> None:
    """results.v1.jsonl holds the rows the live M1 run wrote (schema 1, detector 1).
    The v2 rows in results.jsonl may differ from them only in the fields decision 0004 added."""
    run = GOLDEN_M1 / "acceptance-opus"
    v1 = [json.loads(line) for line in (run / "results.v1.jsonl").read_text().splitlines()]
    v2 = [json.loads(line) for line in (run / "results.jsonl").read_text().splitlines()]
    assert [r["trial_id"] for r in v1] == [r["trial_id"] for r in v2]
    changed = {"schema_version", "detector_version", "agent_files"}
    for old, new in zip(v1, v2, strict=True):
        assert {k: v for k, v in old.items() if k not in changed} == {
            k: v for k, v in new.items() if k not in changed
        }
    assert {r["trial_id"][-3:]: r["agent_files"] for r in v2}["001"] == ["AGENTS.md"]
