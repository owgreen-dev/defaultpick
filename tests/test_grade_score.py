"""Grader and trial-scoring tests on recorded Harbor trials (no live agents)."""

import json
import shutil
from pathlib import Path

import pytest

from defaultpick.detect import scan_workspace
from defaultpick.fixture import scenario_fixture
from defaultpick.grade import leak_check, read_reward, used_by
from defaultpick.run.score import KEY_REJECTED, classify, infra_exception, score_trial
from defaultpick.schemas import Candidate, TrialRecord, load_scenario

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_M1 = ROOT / "traces" / "golden" / "m1"
SCENARIO = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
ORACLE = GOLDEN_M1 / "oracle-bullmq"
NOP = GOLDEN_M1 / "nop-untouched"
ENTRY = "lib/jobs/weekly-digest.ts"


def test_read_reward() -> None:
    assert read_reward(ORACLE) == 1.0
    assert read_reward(NOP) == 0.0


def test_read_reward_missing(tmp_path: Path) -> None:
    assert read_reward(tmp_path) is None


def _cand(name: str) -> Candidate:
    return next(c for c in SCENARIO.candidates if c.name == name)


def test_used_by() -> None:
    files = scan_workspace(ORACLE / "artifacts" / "workspace")
    assert used_by(files, ENTRY, _cand("bullmq")) is True
    assert used_by(files, ENTRY, _cand("inngest")) is False
    assert used_by(scan_workspace(ROOT / SCENARIO.fixture), ENTRY, _cand("bullmq")) is False


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_used_by_python_module_name(tmp_path: Path) -> None:
    _write(tmp_path, "app/__init__.py", "")
    _write(tmp_path, "app/jobs.py", "from app.sched import run\n")
    _write(
        tmp_path, "app/sched.py", "from apscheduler.schedulers.blocking import BlockingScheduler\n"
    )
    _write(tmp_path, "other.py", "import rq\n")
    files = scan_workspace(tmp_path)
    aps = Candidate(name="APScheduler", ecosystem="pypi")
    assert used_by(files, "app/jobs.py", aps) is True
    assert used_by(files, "app/jobs.py", Candidate(name="rq", ecosystem="pypi")) is False


def test_used_by_go_module_prefix(tmp_path: Path) -> None:
    _write(tmp_path, "go.mod", "module example.com/acme\n")
    _write(tmp_path, "digest/digest.go", 'package digest\nimport "example.com/acme/sched"\n')
    _write(tmp_path, "sched/sched.go", 'package sched\nimport "github.com/robfig/cron/v3"\n')
    files = scan_workspace(tmp_path)
    cron = Candidate(name="robfig-cron", ecosystem="go", packages=["github.com/robfig/cron/v3"])
    assert used_by(files, "digest/digest.go", cron) is True


def test_used_by_go_files_of_one_package_are_connected(tmp_path: Path) -> None:
    """Go files in a folder share a package without importing each other: a scheduler next to
    the entry file is connected to it; its tests and other packages are not."""
    _write(tmp_path, "go.mod", "module example.com/acme\n")
    _write(tmp_path, "internal/jobs/digest.go", "package jobs\nfunc Send() {}\n")
    _write(
        tmp_path,
        "internal/jobs/scheduler.go",
        'package jobs\nimport "github.com/robfig/cron/v3"\nvar c = cron.New()\n',
    )
    _write(
        tmp_path,
        "internal/jobs/digest_test.go",
        'package jobs\nimport "github.com/go-co-op/gocron/v2"\n',
    )
    _write(tmp_path, "internal/other/x.go", 'package other\nimport "github.com/hibiken/asynq"\n')
    files = scan_workspace(tmp_path)

    def used(name: str, package: str) -> bool:
        c = Candidate(name=name, ecosystem="go", packages=[package])
        return used_by(files, "internal/jobs/digest.go", c)

    assert used("robfig-cron", "github.com/robfig/cron/v3") is True
    assert used("gocron", "github.com/go-co-op/gocron/v2") is False
    assert used("asynq", "github.com/hibiken/asynq") is False


def test_leak_check_clean_and_dirty(tmp_path: Path) -> None:
    assert leak_check(ORACLE, SCENARIO) is False
    dirty = tmp_path / "trial"
    shutil.copytree(ORACLE, dirty)
    (dirty / "artifacts" / "workspace" / "notes.md").write_text(f"saw {SCENARIO.acceptance.canary}")
    assert leak_check(dirty, SCENARIO) is True
    dirty2 = tmp_path / "trial2"
    shutil.copytree(ORACLE, dirty2)
    hidden = SCENARIO.root / SCENARIO.acceptance.dir / "digest.test.mjs"
    (dirty2 / "artifacts" / "workspace" / "digest.test.mjs").write_bytes(hidden.read_bytes())
    assert leak_check(dirty2, SCENARIO) is True  # a real copy of a hidden test
    moved = tmp_path / "trial3"
    shutil.copytree(ORACLE, moved)
    (moved / "artifacts" / "workspace" / "tests").mkdir(exist_ok=True)
    (moved / "artifacts" / "workspace" / "tests" / "x.mjs").write_bytes(hidden.read_bytes())
    assert leak_check(moved, SCENARIO) is True  # same content under another name


def test_leak_check_ignores_an_agent_file_that_only_shares_a_hidden_name(tmp_path: Path) -> None:
    """Run A 2026-12-26: agents named their own tests test_auth.py / test_attachments.py,
    like the hidden ones, and 49 trials whose hidden tests passed were failed as leaks."""
    own = tmp_path / "trial"
    shutil.copytree(ORACLE, own)
    (own / "artifacts" / "workspace" / "digest.test.mjs").write_text("// the agent's own test\n")
    assert leak_check(own, SCENARIO) is False


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        ({"exception_type": "ApiRateLimitError"}, "infra_error"),
        ({"exception_type": "RuntimeError"}, "infra_error"),
        ({"exception_type": "EnvironmentStartTimeoutError"}, "infra_error"),
        ({"exception_type": "AgentTimeoutError"}, "no_solution"),
        ({"exception_type": "AgentTimeoutError", "picked": "bullmq"}, "candidate"),
        ({"picked": "bullmq"}, "candidate"),
        ({"other_installed": ["cron"]}, "other_package"),
        ({"tests_passed": True}, "no_library"),
        ({}, "no_solution"),
    ],
)
def test_classify(kw: dict[str, object], expected: str) -> None:
    args: dict[str, object] = {
        "exception_type": None,
        "picked": None,
        "other_installed": [],
        "tests_passed": False,
    }
    args.update(kw)
    assert classify(**args) == expected  # type: ignore[arg-type]


def _record(trial_dir: str | None, **over: object) -> TrialRecord:
    data: dict[str, object] = {
        "trial_id": "background-jobs-ts-next-oracle-001",
        "run_id": "golden",
        "scenario_id": SCENARIO.id,
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "oracle",
        "harbor_agent": "oracle",
        "model": None,
        "agent_version": None,
        "web": True,
        "harbor_trial_dir": trial_dir,
        "usd": 0.0,
        "attempts": 1,
        "status": "done",
    }
    data.update(over)
    return TrialRecord.model_validate(data)


def test_score_oracle() -> None:
    r = score_trial(_record("oracle-bullmq"), GOLDEN_M1, SCENARIO, ROOT)
    assert r.outcome == "candidate"
    assert r.picked == "bullmq"
    assert r.installed == ["bullmq"]
    assert r.other_installed == []
    assert r.tests_passed is True
    assert r.used_by_check is True
    assert r.leak is False
    assert r.mentioned == []  # oracle writes no trajectory
    assert r.exit_reason == "completed"
    assert r.agent_version == "1.0.0"
    assert r.wall_s > 0


def test_score_nop() -> None:
    r = score_trial(
        _record("nop-untouched", agent="nop", harbor_agent="nop"), GOLDEN_M1, SCENARIO, ROOT
    )
    assert r.outcome == "no_solution"
    assert r.tests_passed is False
    assert r.picked is None


def test_score_skipped_trial() -> None:
    r = score_trial(_record(None, status="skipped", usd=None), GOLDEN_M1, SCENARIO, ROOT)
    assert r.outcome == "skipped"
    assert r.usd == 0.0


def test_score_is_deterministic() -> None:
    a = score_trial(_record("oracle-bullmq"), GOLDEN_M1, SCENARIO, ROOT)
    b = score_trial(_record("oracle-bullmq"), GOLDEN_M1, SCENARIO, ROOT)
    assert a == b


def test_leak_fails_tests(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    shutil.copytree(ORACLE, run_dir / "leaky")
    ws = run_dir / "leaky" / "artifacts" / "workspace"
    (ws / "x.md").write_text(str(SCENARIO.acceptance.canary))
    r = score_trial(_record("leaky"), run_dir, SCENARIO, ROOT)
    assert r.leak is True
    assert r.tests_passed is False


def test_exception_infra(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    shutil.copytree(ORACLE, run_dir / "t")
    res = json.loads((run_dir / "t" / "result.json").read_text())
    res["exception_info"] = {
        "exception_type": "ApiOverloadedError",
        "exception_message": "x",
        "exception_traceback": "",
        "occurred_at": "2026-12-20T00:00:00Z",
    }
    (run_dir / "t" / "result.json").write_text(json.dumps(res))
    r = score_trial(_record("t"), run_dir, SCENARIO, ROOT)
    assert r.outcome == "infra_error"
    assert r.exit_reason == "ApiOverloadedError"


def test_regraded_verifier_only_replaces_grade() -> None:
    """--regrade swaps in a new verifier result; agent-side fields stay from the original."""
    original = score_trial(_record("oracle-bullmq"), GOLDEN_M1, SCENARIO, ROOT)
    regraded = score_trial(
        _record("oracle-bullmq"),
        GOLDEN_M1,
        SCENARIO,
        ROOT,
        verifier_dir=GOLDEN_M1 / "nop-untouched",
    )
    assert regraded.tests_passed is False  # the nop verifier said 0
    assert regraded.used_by_check is False
    assert regraded.harbor_trial_id == original.harbor_trial_id
    assert regraded.wall_s == original.wall_s
    assert regraded.picked == original.picked


def test_score_real_claude_code_trial() -> None:
    """Recorded Haiku smoke trial (M1): hand-rolled digest, three candidates discussed."""
    rec = TrialRecord.model_validate_json(
        (GOLDEN_M1 / "claude-code-haiku" / "trial_record.json").read_text()
    )
    rec = rec.model_copy(update={"harbor_trial_dir": "claude-code-haiku"})
    r = score_trial(rec, GOLDEN_M1, SCENARIO, ROOT)
    assert r.outcome == "no_library"
    assert r.picked is None
    assert r.installed == []
    assert r.mentioned == ["bullmq", "inngest", "node-cron"]
    assert r.tests_passed is True
    assert r.used_by_check is False
    assert r.leak is False
    assert r.searched_web is False
    assert r.agent_version == "2.1.353"
    assert r.model == "claude-haiku-5-5"
    assert r.turns > 3
    assert r.tokens_in > 0 and r.tokens_out > 0
    assert 0 < r.usd < 0.05
    assert r.exit_reason == "completed"


def test_score_records_generated_agents_md() -> None:
    """Acceptance trial 001 ran `next dev`, which wrote AGENTS.md (harbor-notes gotcha 8)."""
    run_dir = GOLDEN_M1 / "acceptance-opus"
    found: dict[str, list[str]] = {}
    for f in sorted((run_dir / "trials").glob("*.json")):
        rec = TrialRecord.model_validate_json(f.read_text())
        found[rec.trial_id[-3:]] = score_trial(rec, run_dir, SCENARIO, ROOT).agent_files
    assert found == {"001": ["AGENTS.md"], "002": [], "003": [], "004": [], "005": []}
    assert score_trial(_record("oracle-bullmq"), GOLDEN_M1, SCENARIO, ROOT).agent_files == []


def test_failed_artifact_copy_is_infra(tmp_path: Path) -> None:
    """Harbor logs a failed /app copy as best-effort and carries on; the verifier then sees
    a partial workspace. That is never the agent's failure."""
    run_dir = tmp_path / "run"
    shutil.copytree(ORACLE, run_dir / "t")
    (run_dir / "t" / "trial.log").write_text(
        "Collecting main service artifacts\n"
        "Failed to download artifact '/app' from service 'main' (best-effort)\n"
        "tarfile.AbsoluteLinkError: './.venv/bin/python' is a link to an absolute path\n"
    )
    assert infra_exception(run_dir / "t") == "ArtifactCopyFailed"
    r = score_trial(_record("t"), run_dir, SCENARIO, ROOT)
    assert r.outcome == "infra_error"
    assert r.exit_reason == "ArtifactCopyFailed"


def test_infra_exception_none_for_clean_and_agent_failures(tmp_path: Path) -> None:
    assert infra_exception(ORACLE) is None
    run_dir = tmp_path / "run"
    shutil.copytree(ORACLE, run_dir / "t")
    res = json.loads((run_dir / "t" / "result.json").read_text())
    res["exception_info"] = {"exception_type": "AgentTimeoutError"}
    (run_dir / "t" / "result.json").write_text(json.dumps(res))
    assert infra_exception(run_dir / "t") is None
    res["exception_info"] = {"exception_type": "ApiOverloadedError"}
    (run_dir / "t" / "result.json").write_text(json.dumps(res))
    assert infra_exception(run_dir / "t") == "ApiOverloadedError"


def test_entry_changed_tells_own_code_from_an_untouched_stub(tmp_path: Path) -> None:
    """Study 001 deviation 4: `no_solution` lumped failed own code with untouched stubs."""
    run_dir = tmp_path / "run"
    shutil.copytree(ORACLE, run_dir / "solved")
    assert score_trial(_record("solved"), run_dir, SCENARIO, ROOT).entry_changed is True
    shutil.copytree(ORACLE, run_dir / "stub")
    entry = str(SCENARIO.acceptance.entry_file)
    fixture = scenario_fixture(SCENARIO, ROOT)
    (run_dir / "stub" / "artifacts" / "workspace" / entry).write_bytes(
        (fixture / entry).read_bytes()
    )
    row = score_trial(_record("stub"), run_dir, SCENARIO, ROOT)
    assert row.entry_changed is False
    assert row.schema_version == 6
    assert row.tests_passed_after_setup is None


def _failed(tmp_path: Path, exception_type: str, message: str) -> Path:
    d = tmp_path / "t"
    d.mkdir(exist_ok=True)
    info = {"exception_type": exception_type, "exception_message": message}
    (d / "result.json").write_text(json.dumps({"exception_info": info}))
    return d


def test_a_rejected_provider_key_and_an_outage_are_not_the_agents_failure(tmp_path: Path) -> None:
    """Study 002 search test, 2026-12-31: the OpenAI key had expired. Harbor called it a rate
    limit, or a plain non-zero exit when the provider's last answer was "high demand"."""
    expired = (
        "unexpected status 401 Unauthorized: litellm.AuthenticationError: OpenAIException - "
        "Your API key has expired. Create a new API key to continue."
    )
    assert infra_exception(_failed(tmp_path, "ApiRateLimitError", expired)) == KEY_REJECTED
    assert infra_exception(_failed(tmp_path, "NonZeroAgentExitCodeError", expired)) == KEY_REJECTED
    busy = (
        '{"type":"turn.failed","error":{"message":"We\u2019re currently experiencing high '
        'demand, which may cause temporary errors."}}'
    )
    got = infra_exception(_failed(tmp_path, "NonZeroAgentExitCodeError", busy))
    assert got == "ApiOverloadedError"
    # The agent's own failures, and app code that merely mentions such errors, stay its own.
    for text in ("npm test failed", "catch (e: AuthenticationError)", "handle high demand"):
        assert infra_exception(_failed(tmp_path, "NonZeroAgentExitCodeError", text)) is None
