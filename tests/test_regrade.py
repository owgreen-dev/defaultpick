"""Regrading saved trials with restored dependencies (decision 0020). No Docker."""

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from defaultpick.cli import app
from defaultpick.run import regrade as rg
from defaultpick.run.runner import rescore
from defaultpick.schemas import RunManifest, TrialRecord, load_scenario

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_M1 = ROOT / "traces" / "golden" / "m1"
ORACLE = GOLDEN_M1 / "oracle-bullmq"
SID = "background-jobs/ts-next"
SCENARIO = load_scenario(ROOT / "scenarios" / SID)
MANIFEST = GOLDEN_M1 / "acceptance-opus" / "manifest.json"


def _run_dir(tmp_path: Path, n: int = 1) -> Path:
    run_dir = tmp_path / "runs" / "r1"
    old = RunManifest.model_validate_json(MANIFEST.read_text())
    run_dir.mkdir(parents=True)
    (run_dir / "manifest.json").write_text(
        old.model_copy(update={"run_id": "r1", "scenarios": [SID]}).model_dump_json()
    )
    (run_dir / "trials").mkdir()
    for i in range(1, n + 1):
        tid = f"background-jobs-ts-next-oracle-{i:03d}"
        shutil.copytree(ORACLE, run_dir / "jobs" / f"{tid}-a1" / f"{tid}__x")
        rec = TrialRecord(
            trial_id=tid,
            run_id="r1",
            scenario_id=SID,
            prompt_id="p1",
            persona="terse",
            agent="oracle",
            harbor_agent="oracle",
            model=None,
            agent_version=None,
            web=True,
            harbor_trial_dir=f"jobs/{tid}-a1/{tid}__x",
            usd=0.0,
            attempts=1,
            status="done",
            pruned=["node_modules"],
        )
        (run_dir / "trials" / f"{tid}.json").write_text(rec.model_dump_json())
    return run_dir


class FakeVerifier:
    """Stands in for `harbor job regrade`: writes a trial dir with the given reward."""

    def __init__(
        self, delivered: float | None = 1.0, after: float | None = None, rule: str | None = "a"
    ) -> None:
        self.delivered, self.after, self.rule = delivered, after, rule
        self.calls: list[tuple[str, bool]] = []
        self.had_deps: list[bool] = []

    def __call__(self, job_dir: Path, task_dir: Path, out_dir: Path, setup: bool) -> Path | None:
        self.calls.append((task_dir.name, setup))
        ws = next(job_dir.glob("*/artifacts/workspace"))
        self.had_deps.append((ws / "node_modules" / "dep").is_dir())
        reward = self.after if setup else self.delivered
        if reward is None and not setup:
            return None
        d = out_dir / "trial__y"
        (d / "verifier").mkdir(parents=True)
        (d / "result.json").write_text(
            json.dumps({"verifier_result": {"rewards": {"reward": reward or 0.0}}})
        )
        if setup:
            (d / "verifier" / "setup.json").write_text(
                json.dumps({"rule": self.rule, "exit_codes": [0]})
            )
        return d


def _yes(_scenario: object) -> bool:
    return True


def _changed(_task: Path) -> str:
    return "changed"


def _restore(workspace: Path, _stack: str) -> None:
    (workspace / "node_modules" / "dep").mkdir(parents=True)


def test_regrade_restores_deps_and_leaves_the_original_alone(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    fake = FakeVerifier(delivered=0.0)
    failed = rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)
    assert failed == []
    assert fake.had_deps == [True]
    original = next(run_dir.glob("jobs/*/*/artifacts/workspace"))
    assert not (original / "node_modules").exists()
    assert not list((run_dir / "regrade").glob(".staging/*"))
    rows, _ = rescore(run_dir, ROOT)
    assert rows[0].tests_passed is False  # the regrade replaced the recorded pass
    assert rows[0].tests_passed_after_setup is None


def test_regrade_is_resumable_and_reruns_when_the_tests_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = _run_dir(tmp_path, n=2)
    fake = FakeVerifier()
    rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)
    rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)
    assert len(fake.calls) == 2  # the second call found both already graded
    monkeypatch.setattr(rg, "tests_digest", _changed)
    rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)
    assert len(fake.calls) == 4


def test_regrade_reports_infra_failures_and_retries_them(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    tid = "background-jobs-ts-next-oracle-001"
    assert rg.regrade_run(
        run_dir, ROOT, verifier=FakeVerifier(delivered=None), restore=_restore
    ) == [tid]
    rows, _ = rescore(run_dir, ROOT)
    assert rows[0].tests_passed is True  # nothing stored: still the recorded grade
    fake = FakeVerifier()
    assert rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore) == []
    assert len(fake.calls) == 1


def test_a_failed_restore_is_reported_not_graded(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)

    def broken(_w: Path, _s: str) -> None:
        raise rg.RestoreError("npm ci failed")

    fake = FakeVerifier()
    assert len(rg.regrade_run(run_dir, ROOT, verifier=fake, restore=broken)) == 1
    assert fake.calls == []


@pytest.mark.parametrize(
    ("after", "rule", "expected"), [(1.0, "a", True), (0.0, "a", False), (0.0, None, None)]
)
def test_setup_pass_runs_only_for_failures_with_a_setup_service(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    after: float,
    rule: str | None,
    expected: bool | None,
) -> None:
    run_dir = _run_dir(tmp_path)
    monkeypatch.setattr(rg, "has_setup", _yes)
    fake = FakeVerifier(delivered=0.0, after=after, rule=rule)
    assert rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore) == []
    assert [setup for _, setup in fake.calls] == [False, True]
    rows, _ = rescore(run_dir, ROOT)
    assert rows[0].tests_passed is False
    assert rows[0].tests_passed_after_setup is expected


def test_setup_pass_skipped_when_it_works_as_delivered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = _run_dir(tmp_path)
    monkeypatch.setattr(rg, "has_setup", _yes)
    fake = FakeVerifier(delivered=1.0)
    rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)
    assert [setup for _, setup in fake.calls] == [False]


def test_scenario_filter(tmp_path: Path) -> None:
    fake = FakeVerifier()
    rg.regrade_run(
        _run_dir(tmp_path), ROOT, verifier=fake, restore=_restore, scenarios=["email/ts-next"]
    )
    assert fake.calls == []


def test_lock_key_follows_lock_and_manifest(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "package-lock.json").write_text("{}")
    a = rg.lock_key(tmp_path, "ts-next")
    (tmp_path / "README.md").write_text("x")
    assert rg.lock_key(tmp_path, "ts-next") == a
    (tmp_path / "package-lock.json").write_text('{"x":1}')
    assert rg.lock_key(tmp_path, "ts-next") != a
    (tmp_path / "package-lock.json").unlink()
    with pytest.raises(rg.RestoreError, match=r"package-lock\.json"):
        rg.lock_key(tmp_path, "ts-next")


@pytest.mark.parametrize("stack", ["ts-next", "ts-node-api", "py-fastapi", "go-chi"])
def test_restore_image_reuses_the_sandbox_pins(stack: str) -> None:
    text = rg.restore_dockerfile(ROOT, stack)
    sandbox = (ROOT / "images" / stack / "Dockerfile").read_text()
    lines = text.strip().splitlines()
    assert lines[0].startswith("FROM ") and "@sha256:" in lines[0]
    assert all(line in sandbox for line in lines)
    assert ("astral-sh/uv" in text) == (stack == "py-fastapi")
    assert "claude" not in text


def test_record_links_lists_relative_links_only(tmp_path: Path) -> None:
    nm = tmp_path / "node_modules"
    (nm / ".bin").mkdir(parents=True)
    (nm / ".bin" / "tsx").symlink_to("../tsx/cli.mjs")
    (nm / ".bin" / "abs").symlink_to("/usr/bin/env")
    (nm / "a" / "node_modules" / ".bin").mkdir(parents=True)
    (nm / "a" / "node_modules" / ".bin" / "x").symlink_to("../x/x.js")
    rg.record_links(tmp_path)
    assert json.loads((nm / ".stackpicks-links.json").read_text()) == {
        ".bin/tsx": "../tsx/cli.mjs",
        "a/node_modules/.bin/x": "../x/x.js",
    }
    rg.record_links(tmp_path / "a")  # no node_modules: nothing to do


def test_a_second_regrade_of_the_same_run_is_refused(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)

    class Nested(FakeVerifier):
        def __call__(self, job_dir: Path, task_dir: Path, out_dir: Path, setup: bool):
            with pytest.raises(rg.RegradeBusyError, match="already being regraded"):
                rg.regrade_run(run_dir, ROOT, verifier=FakeVerifier(), restore=_restore)
            return super().__call__(job_dir, task_dir, out_dir, setup)

    fake = Nested()
    assert rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore) == []
    assert len(fake.calls) == 1
    rg.regrade_run(run_dir, ROOT, verifier=fake, restore=_restore)  # released afterwards


def test_rescore_says_when_only_part_of_a_run_is_regraded(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path, n=2)
    messages: list[str] = []
    rescore(run_dir, ROOT, echo=messages.append)
    assert messages == []  # never regraded: nothing to say
    first = run_dir / "trials" / "background-jobs-ts-next-oracle-001.json"
    hidden = tmp_path / "held.json"
    first.rename(hidden)
    rg.regrade_run(run_dir, ROOT, verifier=FakeVerifier(), restore=_restore)
    hidden.rename(first)
    rescore(run_dir, ROOT, echo=messages.append)
    assert messages == ["1 of 2 trials have a stored regrade; the rest keep their recorded grade"]


def test_cli_refuses_unknown_run_and_scenario(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    cli = CliRunner()
    runs = str(run_dir.parent)
    assert cli.invoke(app, ["regrade", "nope", "--runs-dir", runs]).exit_code == 2
    r = cli.invoke(app, ["regrade", "r1", "--runs-dir", runs, "--scenario", "email/nope"])
    assert r.exit_code == 2
    assert "not in this run: email/nope" in r.output


@pytest.mark.parametrize(
    ("sid", "expected"),
    [("auth/ts-next", True), ("feature-flags/py-fastapi", True), ("email/py-fastapi", False)],
)
def test_scenarios_with_a_setup_pass(sid: str, expected: bool) -> None:
    root = Path(__file__).resolve().parent.parent
    assert rg.has_setup(load_scenario(root / "scenarios" / sid)) is expected
