"""Runner tests with a fake `harbor` binary and a fake LiteLLM proxy (no Docker, no agents)."""

import json
import os
import shutil
from pathlib import Path
from types import TracebackType
from typing import Any, ClassVar, cast

import pytest

from defaultpick.run.runner import (
    AGENTS,
    build_harbor_cmd,
    child_env,
    docker_builder,
    prune_workspace,
    rescore,
    run,
    trial_allowed,
)
from defaultpick.schemas import RunManifest, TrialRecord, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT / "scenarios" / "background-jobs" / "ts-next"
SCENARIO = load_scenario(SCENARIO_DIR)
GOLDEN_M1 = ROOT / "traces" / "golden" / "m1"


def _calls(tmp_path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (tmp_path / "harbor-calls.jsonl").read_text().splitlines()]


class FakeProxy:
    """LiteLLM stand-in: one team per run, one key per trial. A key's spend is `per_trial`
    for every fake harbor run made with it; the team's spend is the sum over its keys."""

    instances: ClassVar[list["FakeProxy"]] = []

    def __init__(
        self, project: str, per_trial: float = 0.5, unpriced_models: tuple[str, ...] = ()
    ) -> None:
        self.project = project
        self.per_trial = per_trial
        self.unpriced_models = unpriced_models
        self.teams: list[tuple[str, float]] = []
        self.minted: list[tuple[str, float, str | None]] = []
        self.keys: list[str] = []
        self.entered = False
        self.exited = False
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

    def unpriced(self, models: list[str]) -> list[str]:
        return [m for m in models if m in self.unpriced_models]

    def create_team(self, alias: str, max_budget: float) -> str:
        self.teams.append((alias, max_budget))
        return "team-1"

    def mint_key(self, alias: str, max_budget: float, team_id: str | None = None) -> str:
        self.minted.append((alias, max_budget, team_id))
        key = f"sk-virtual-{len(self.minted)}"
        self.keys.append(key)
        return key

    def key_spend(self, key: str) -> float:
        log = Path(os.environ["FAKE_HARBOR_LOG"])
        lines = log.read_text().splitlines() if log.is_file() else []
        n = sum(1 for x in lines if json.loads(x).get("vkey") == key)
        return round(self.per_trial * n, 6)

    def team_spend(self, team_id: str) -> float:
        return round(sum(self.key_spend(k) for k in self.keys), 6)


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
    assert "--ak version=2.1.358" in s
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
        history=[],
    )
    proxy = FakeProxy.instances[-1]
    assert proxy.entered and proxy.exited
    # The run's hard cap is the team budget; each trial gets its own key in that team.
    assert [b for _, b in proxy.teams] == [10.0]
    assert len(proxy.minted) == 3
    assert all(team == "team-1" for _, _, team in proxy.minted)
    assert all(cap <= SCENARIO.budget.max_usd for _, cap, _ in proxy.minted)
    calls = _calls(tmp_path)
    assert len(calls) == 3
    assert len({c["vkey"] for c in calls}) == 3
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
            text = f.read_text(errors="ignore")
            assert "sk-real-secret" not in text, f
            for key in proxy.keys:
                assert key not in text, f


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
        history=[],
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
    The rows in results.jsonl may differ from them only in the fields decision 0004 added,
    plus `target`, which decision 0016 added (null for discovery runs), `picked_via` and
    the grader version, which decision 0017 added, and `entry_changed` and
    `tests_passed_after_setup`, which decision 0020 added."""
    run = GOLDEN_M1 / "acceptance-opus"
    v1 = [json.loads(line) for line in (run / "results.v1.jsonl").read_text().splitlines()]
    v2 = [json.loads(line) for line in (run / "results.jsonl").read_text().splitlines()]
    assert [r["trial_id"] for r in v1] == [r["trial_id"] for r in v2]
    changed = {
        "schema_version",
        "detector_version",
        "agent_files",
        "target",
        "picked_via",
        "grader_version",
        "entry_changed",
        "tests_passed_after_setup",
    }
    for old, new in zip(v1, v2, strict=True):
        assert {k: v for k, v in old.items() if k not in changed} == {
            k: v for k, v in new.items() if k not in changed
        }
    assert {r["trial_id"][-3:]: r["agent_files"] for r in v2}["001"] == ["AGENTS.md"]


# --- M4: three agents, concurrency, budget cuts, price guard, pruning ----------------------

LIVE_ENV = {"ANTHROPIC_API_KEY": "sk-real-a", "OPENAI_API_KEY": "sk-real-o"}


def _run(tmp_path: Path, fake_harbor: Path, agents: list[str], trials: int, **kw: object) -> Path:
    args: dict[str, object] = {
        "harbor_bin": fake_harbor,
        "env": {**os.environ, **LIVE_ENV},
        "proxy_factory": FakeProxy,
        "settle_s": 0,
        "history": [],
    }
    args.update(kw)
    budget = cast(float, args.pop("budget", 20.0))
    return run(
        [SCENARIO_DIR],
        agents,
        trials,
        budget,
        7,
        tmp_path / "runs",
        ROOT,
        **args,  # type: ignore[arg-type]
    )


def test_codex_and_opencode_profiles(tmp_path: Path) -> None:
    def cmd(agent: str) -> str:
        return " ".join(
            build_harbor_cmd(
                Path("harbor"),
                tmp_path,
                tmp_path,
                "j",
                AGENTS[agent],
                SCENARIO,
                1.0,
                "http://host.docker.internal:4000",
                None,
            )
        )

    codex = cmd("codex")
    assert "-a codex " in codex
    assert "-m openai/gpt-6.3-astra" in codex
    assert "--ak version=0.179.0" in codex
    assert "--base-url http://host.docker.internal:4000/v1" in codex
    assert "max_turns" not in codex and "max_budget_usd" not in codex
    opencode = cmd("opencode")
    assert "-a opencode-v2 " in opencode
    assert "-m anthropic/claude-opus-5-5" in opencode
    assert "--ak version=2.7.0" in opencode
    assert "--base-url http://host.docker.internal:4000/v1" in opencode
    assert "--atif-version 1" in opencode  # OpenCode emits ATIF v1 only


def test_codex_needs_openai_key(tmp_path: Path, fake_harbor: Path) -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        run(
            [SCENARIO_DIR],
            ["codex"],
            1,
            5.0,
            1,
            tmp_path / "runs",
            ROOT,
            harbor_bin=fake_harbor,
            env={"ANTHROPIC_API_KEY": "k"},
            history=[],
        )


def test_three_agents_interleaved_one_key_per_trial(tmp_path: Path, fake_harbor: Path) -> None:
    FakeProxy.instances.clear()
    run_dir = _run(tmp_path, fake_harbor, ["claude-code", "codex", "opencode"], 2)
    calls = _calls(tmp_path)
    agents = [c["argv"][c["argv"].index("-a") + 1] for c in calls]
    assert sorted(agents) == [
        "claude-code",
        "claude-code",
        "codex",
        "codex",
        "opencode-v2",
        "opencode-v2",
    ]
    assert len(set(agents[:3])) == 3  # interleaved, not grouped
    assert len({c["vkey"] for c in calls}) == 6
    rows = _results(run_dir)
    assert {r.agent for r in rows} == {"claude-code", "codex", "opencode"}
    assert all(r.usd == 0.5 for r in rows)
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    assert {a.id: a.agent_version for a in manifest.agents} == {
        "claude-code": "2.1.358",
        "codex": "0.179.0",
        "opencode": "2.7.0",
    }


def test_concurrency_limit(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_HARBOR_SLEEP", "0.4")
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        5,
        None,
        1,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
        concurrency=2,
        history=[],
    )
    spans = [(c["start"], c["end"]) for c in _calls(tmp_path)]
    assert len(spans) == 5

    def overlap_at(t: float) -> int:
        return sum(1 for s, e in spans if s <= t < e)

    peak = max(overlap_at(s) for s, _ in spans)
    assert peak == 2
    assert len(_results(run_dir)) == 5
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    assert manifest.concurrency == 2


def test_budget_cut_in_agent_log_is_not_retried(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_HARBOR_BUDGET_CUT_CALLS", "2")
    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 3)
    rows = _results(run_dir)
    assert [r.outcome == "budget_exceeded" for r in rows] == [False, True, False]
    assert rows[1].exit_reason == "budget_exceeded"
    assert len(_calls(tmp_path)) == 3  # no retry for the cut trial
    recs = {
        r.trial_id: r
        for r in (
            TrialRecord.model_validate_json(p.read_text())
            for p in (run_dir / "trials").glob("*.json")
        )
    }
    assert recs[rows[1].trial_id].status == "budget_exceeded"
    assert recs[rows[1].trial_id].attempts == 1


def test_trial_that_spends_its_whole_key_cap_counts_as_budget_exceeded(
    tmp_path: Path, fake_harbor: Path
) -> None:
    def pricey(project: str) -> FakeProxy:
        return FakeProxy(project, per_trial=2.5)  # more than the scenario's max_usd (2.0)

    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 1, proxy_factory=pricey)
    assert _results(run_dir)[0].outcome == "budget_exceeded"


def test_half_dollar_budget_stops_cleanly(tmp_path: Path, fake_harbor: Path) -> None:
    """M4 acceptance in miniature: $0.50, about $0.19 a trial, the rest skipped."""

    def cheap(project: str) -> FakeProxy:
        return FakeProxy(project, per_trial=0.19)

    history = [r for r in rescore_rows() if r.agent == "claude-code"]
    run_dir = _run(
        tmp_path, fake_harbor, ["claude-code"], 6, proxy_factory=cheap, budget=0.5, history=history
    )
    rows = _results(run_dir)
    assert len(rows) == 6
    ran = [r for r in rows if r.outcome != "skipped"]
    assert len(ran) == 2
    assert all(r.exit_reason == "skipped" for r in rows if r.outcome == "skipped")
    assert sum(r.usd for r in ran) <= 0.5
    assert FakeProxy.instances[-1].exited


def rescore_rows() -> list[TrialResult]:
    lines = (GOLDEN_M1 / "acceptance-opus" / "results.jsonl").read_text().splitlines()
    return [TrialResult.model_validate_json(x) for x in lines]


def test_unpriced_model_refuses_to_run(tmp_path: Path, fake_harbor: Path) -> None:
    def no_price(project: str) -> FakeProxy:
        return FakeProxy(project, unpriced_models=("gpt-6.3-astra",))

    with pytest.raises(ValueError, match=r"gpt-6\.3-astra.*no price"):
        _run(tmp_path, fake_harbor, ["claude-code", "codex"], 1, proxy_factory=no_price)
    assert not (tmp_path / "harbor-calls.jsonl").exists()


def test_node_modules_pruned_after_scoring(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_HARBOR_NODE_MODULES", "1")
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
        history=[],
    )
    rec = TrialRecord.model_validate_json(next((run_dir / "trials").glob("*.json")).read_text())
    assert rec.pruned == ["node_modules"]
    assert rec.harbor_trial_dir is not None
    workspace = run_dir / rec.harbor_trial_dir / "artifacts" / "workspace"
    assert workspace.is_dir()
    assert not (workspace / "node_modules").exists()
    assert _results(run_dir)[0].outcome == "candidate"
    _rows, mismatches = rescore(run_dir, ROOT)
    assert mismatches == 0
    with pytest.raises(ValueError, match="pruned"):
        rescore(run_dir, ROOT, regrade=True, harbor_bin=fake_harbor)


def test_keep_workspaces_skips_pruning(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_HARBOR_NODE_MODULES", "1")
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
        history=[],
        keep_workspaces=True,
    )
    rec = TrialRecord.model_validate_json(next((run_dir / "trials").glob("*.json")).read_text())
    assert rec.pruned == []
    assert rec.harbor_trial_dir is not None
    assert (run_dir / rec.harbor_trial_dir / "artifacts" / "workspace" / "node_modules").is_dir()


def test_image_preinstalls_every_live_agent_at_its_pinned_version() -> None:
    """Harbor skips its own install only when the image already has the pinned version."""
    dockerfile = (ROOT / "images" / "ts-next" / "Dockerfile").read_text()
    for profile in AGENTS.values():
        if profile.live:
            assert profile.npm_package, profile.id
            assert f"{profile.npm_package}@{profile.version}" in dockerfile, profile.id


def _cmd(tmp_path: Path, agent: str) -> list[str]:
    return build_harbor_cmd(
        Path("harbor"),
        tmp_path,
        tmp_path,
        "j",
        AGENTS[agent],
        SCENARIO,
        1.0,
        "http://host.docker.internal:4000" if AGENTS[agent].live else None,
        None,
    )


@pytest.mark.parametrize("agent", ["claude-code", "codex", "opencode", "oracle"])
def test_trials_leave_no_images_behind(tmp_path: Path, agent: str) -> None:
    # Harbor's default --delete removes each trial's image. With the docker-driver
    # builder (docker_builder) a cached rebuild takes about 5 s, so keeping images
    # (--no-delete) saved nothing and left two image tags per trial (measured 2026-12-21).
    cmd = _cmd(tmp_path, agent)
    assert "--no-delete" not in cmd


def test_codex_streams_over_http_not_websocket(tmp_path: Path) -> None:
    # Codex's built-in `openai` provider opens a Responses WebSocket first; 4 of 12 M4
    # Codex trials went silent on it until the agent timeout. A custom provider with
    # supports_websockets = false uses SSE, which has an idle timeout and retries.
    cmd = _cmd(tmp_path, "codex")
    configs = [
        cmd[i + 1] for i, a in enumerate(cmd) if a == "--ak" and cmd[i + 1].startswith("config=")
    ]
    assert len(configs) == 1
    config = json.loads(configs[0].removeprefix("config="))
    provider = config["model_providers"][config["model_provider"]]
    assert config["model_provider"] not in ("openai", "ollama", "lmstudio")  # reserved ids
    assert provider["supports_websockets"] is False
    assert provider["wire_api"] == "responses"
    assert provider["env_key"] == "OPENAI_API_KEY"
    assert "base_url" not in provider  # Harbor fills it from --base-url
    for other in ("claude-code", "opencode"):
        assert not any(a.startswith("config=") for a in _cmd(tmp_path, other))


def _fake_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text("#!/bin/sh\n" + script + "\n")
    docker.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def test_docker_builder_is_the_current_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A docker-driver builder is named after its context; a docker-container builder
    # (e.g. one made for SAM builds) exports a tarball and `docker load`s it every trial.
    _fake_docker(tmp_path, monkeypatch, '[ "$1 $2" = "context show" ] && echo desktop-linux')
    assert docker_builder() == "desktop-linux"


def test_docker_builder_none_when_docker_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_docker(tmp_path, monkeypatch, "exit 1")
    assert docker_builder() is None
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert docker_builder() is None


def test_child_env_sets_the_builder() -> None:
    env = child_env({"PATH": "/bin", "BUILDX_BUILDER": "lambda-builder"}, None, "desktop-linux")
    assert env["BUILDX_BUILDER"] == "desktop-linux"
    assert "BUILDX_BUILDER" not in child_env({"PATH": "/bin"}, None)


def test_run_builds_with_the_context_builder(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("defaultpick.run.runner.docker_builder", lambda: "ctx-builder")
    run(
        [SCENARIO_DIR],
        ["oracle"],
        1,
        None,
        1,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
        history=[],
    )
    assert [c["builder"] for c in _calls(tmp_path)] == ["ctx-builder"]


def test_failed_artifact_copy_is_infra_but_not_retried(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cause is usually in the agent's workspace (an absolute symlink), so a retry
    would pay for the same failure again."""
    monkeypatch.setenv("FAKE_HARBOR_ARTIFACT_FAIL", "1")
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
    assert rows[0].outcome == "infra_error"
    assert rows[0].exit_reason == "ArtifactCopyFailed"
    rec = TrialRecord.model_validate_json(next((run_dir / "trials").glob("*.json")).read_text())
    assert rec.status == "infra_error"
    assert rec.attempts == 1
    assert len(_calls(tmp_path)) == 1


def test_prune_removes_dependency_dirs_including_read_only(tmp_path: Path) -> None:
    """node_modules, the Python venv and Go's module cache (read-only files and dirs)."""
    ws = tmp_path / "trial" / "artifacts" / "workspace"
    for rel in ("node_modules/a/index.js", ".venv/bin/python", ".gomodcache/m@v1/m.go"):
        (ws / rel).parent.mkdir(parents=True, exist_ok=True)
        (ws / rel).write_text("x")
    (ws / "app.py").write_text("print(1)\n")
    gomod = ws / ".gomodcache" / "m@v1"
    (gomod / "m.go").chmod(0o444)
    gomod.chmod(0o555)
    assert prune_workspace(tmp_path / "trial") == [".gomodcache", ".venv", "node_modules"]
    assert sorted(p.name for p in ws.iterdir()) == ["app.py"]


# --- M7: directed mode (--package) ---------------------------------------------------------


def test_directed_oracle_run_records_target(tmp_path: Path, fake_harbor: Path) -> None:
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
        target="croner",
    )
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    assert manifest.target == "croner"
    records = [
        TrialRecord.model_validate_json(p.read_text()) for p in (run_dir / "trials").glob("*.json")
    ]
    assert {r.target for r in records} == {"croner"}
    rows = _results(run_dir)
    assert {r.target for r in rows} == {"croner"}
    assert {r.mode for r in rows} == {"directed"}
    # the oracle uses the reference named after the target when there is one
    croner = (SCENARIO_DIR / "reference" / "croner" / "solve.sh").read_text()
    for task in (run_dir / "tasks").iterdir():
        assert (task / "solution" / "solve.sh").read_text() == croner
    for task in (run_dir / "tasks").iterdir():
        assert "Use the `croner` package for this." in (task / "instruction.md").read_text()
    again, mismatches = rescore(run_dir, ROOT)
    assert mismatches == 0
    assert again == rows


def test_directed_run_rejects_a_non_candidate(tmp_path: Path, fake_harbor: Path) -> None:
    with pytest.raises(ValueError, match="not a candidate"):
        run(
            [SCENARIO_DIR],
            ["oracle"],
            1,
            None,
            42,
            tmp_path / "runs",
            ROOT,
            harbor_bin=fake_harbor,
            env=dict(os.environ),
            target="left-pad",
        )
    assert not (tmp_path / "harbor-calls.jsonl").exists()


def test_provider_usage_limit_is_not_retried_and_stops_that_provider(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2026-12-26 pilot: the Anthropic org hit its monthly spend limit. Each later Claude
    Code and OpenCode trial was retried 3 times at $0; Codex (OpenAI) was unaffected."""
    monkeypatch.setenv("FAKE_HARBOR_USAGE_LIMIT_CALLS", "1")
    run_dir = _run(tmp_path, fake_harbor, ["claude-code", "codex", "opencode"], 2, concurrency=1)
    calls = _calls(tmp_path)
    agents = [c["argv"][c["argv"].index("-a") + 1] for c in calls]
    assert agents == ["claude-code", "codex", "codex"]  # no retry, no later Anthropic trial
    rows = _results(run_dir)
    by_agent: dict[str, list[str]] = {}
    for r in rows:
        by_agent.setdefault(r.agent, []).append(r.outcome)
    assert by_agent["claude-code"] == ["infra_error", "skipped"]
    assert by_agent["opencode"] == ["skipped", "skipped"]
    assert by_agent["codex"] == ["candidate", "candidate"]
    recs = [
        TrialRecord.model_validate_json(p.read_text()) for p in (run_dir / "trials").glob("*.json")
    ]
    assert [r.attempts for r in recs if r.status == "infra_error"] == [1]


def test_a_rejected_key_stops_that_provider_and_a_resume_runs_those_trials(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2026-12-31: the OpenAI key had expired; five Codex trials made 14 useless attempts."""
    monkeypatch.setenv("FAKE_HARBOR_DEAD_KEY_CALLS", "1")
    run_dir = _run(tmp_path, fake_harbor, ["codex"], 2, budget=5.0, concurrency=1)
    assert len(_calls(tmp_path)) == 1  # no retry, no later trial with that key
    assert [r.outcome for r in _results(run_dir)] == ["infra_error", "skipped"]
    monkeypatch.delenv("FAKE_HARBOR_DEAD_KEY_CALLS")
    _run(tmp_path, fake_harbor, ["codex"], 2, budget=5.0, concurrency=1, resume=run_dir)
    assert [r.outcome for r in _results(run_dir)] == ["candidate", "candidate"]


def test_resume_runs_only_the_missing_trials_in_the_same_run(
    tmp_path: Path, fake_harbor: Path
) -> None:
    """2026-12-27: Run B stopped at 28 of 216 trials when the Mac ran out of memory."""
    FakeProxy.instances.clear()
    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 3, budget=5.0)
    rows = _results(run_dir)
    lost = rows[-1].trial_id  # finished, but its result never got written
    kept = [r for r in rows if r.trial_id != lost]
    (run_dir / "results.jsonl").write_text("".join(r.model_dump_json() + "\n" for r in kept))
    (run_dir / "trials" / f"{lost}.json").unlink()
    manifest_before = (run_dir / "manifest.json").read_text()

    again = _run(tmp_path, fake_harbor, ["claude-code"], 3, budget=5.0, resume=run_dir)
    assert again == run_dir
    assert (run_dir / "manifest.json").read_text() == manifest_before
    calls = _calls(tmp_path)
    assert len(calls) == 4  # 3 first time, then only the lost trial
    assert calls[-1]["argv"][calls[-1]["argv"].index("--job-name") + 1] == f"{lost}-a2"
    assert sorted(r.trial_id for r in _results(run_dir)) == sorted(r.trial_id for r in rows)
    alias, cap = FakeProxy.instances[-1].teams[0]
    assert alias.endswith("-resume1")
    assert cap == pytest.approx(5.0 - 0.5 * 2)  # budget minus what the kept rows spent


def test_resume_runs_trials_that_were_skipped_or_refused_for_quota(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2026-12-27: OpenAI's quota ran out at trial 44 of 216; the other 172 were skipped."""
    FakeProxy.instances.clear()
    monkeypatch.setenv("FAKE_HARBOR_USAGE_LIMIT_CALLS", "2")
    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 4, budget=5.0)
    before = _results(run_dir)
    assert [r.outcome for r in before[1:]] == ["infra_error", "skipped", "skipped"]
    old_text = (run_dir / "results.jsonl").read_text()

    monkeypatch.delenv("FAKE_HARBOR_USAGE_LIMIT_CALLS")
    _run(tmp_path, fake_harbor, ["claude-code"], 4, budget=5.0, resume=run_dir)
    after = _results(run_dir)
    assert len(_calls(tmp_path)) == 5  # 2 the first time, then the 3 that never ran properly
    assert after[0] == before[0]  # the finished trial is kept as it was
    assert sorted(r.trial_id for r in after) == sorted(r.trial_id for r in before)
    assert not {r.outcome for r in after} & {"infra_error", "skipped"}
    assert (run_dir / "logs" / "results-before-resume-1.jsonl").read_text() == old_text
    _, cap = FakeProxy.instances[-1].teams[0]
    assert cap == pytest.approx(5.0 - sum(r.usd for r in before))  # refused trials count too


def test_resume_can_raise_the_budget_only_when_told_to(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2027-01-01: study 002 part 1 hit its cap with 17 of 180 trials skipped."""
    FakeProxy.instances.clear()
    monkeypatch.setenv("FAKE_HARBOR_USAGE_LIMIT_CALLS", "2")
    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 4, budget=5.0)
    monkeypatch.delenv("FAKE_HARBOR_USAGE_LIMIT_CALLS")
    before = _results(run_dir)
    files = {p: (run_dir / p).read_text() for p in ("manifest.json", "results.jsonl")}

    def resume(budget: float, raise_budget: bool) -> Path:
        return _run(
            tmp_path,
            fake_harbor,
            ["claude-code"],
            4,
            budget=budget,
            resume=run_dir,
            raise_budget=raise_budget,
        )

    with pytest.raises(ValueError, match=r"budget_usd .*--raise-budget"):
        resume(7.0, False)
    with pytest.raises(ValueError, match="below"):
        resume(4.0, True)
    assert {p: (run_dir / p).read_text() for p in files} == files  # refusals change nothing

    resume(7.0, True)
    assert not {r.outcome for r in _results(run_dir)} & {"infra_error", "skipped"}
    _, cap = FakeProxy.instances[-1].teams[0]
    assert cap == pytest.approx(7.0 - sum(r.usd for r in before))  # a total, not an extra
    assert (run_dir / "manifest.json").read_text() == files["manifest.json"]
    assert "budget raised from $5 to $7" in (run_dir / "logs" / "resume-1.txt").read_text()


def test_raise_budget_needs_a_run_to_resume(tmp_path: Path, fake_harbor: Path) -> None:
    with pytest.raises(ValueError, match="--resume"):
        _run(tmp_path, fake_harbor, ["claude-code"], 1, budget=5.0, raise_budget=True)
    assert not list((tmp_path / "runs").glob("*"))


def test_resume_refuses_a_different_matrix(tmp_path: Path, fake_harbor: Path) -> None:
    run_dir = _run(tmp_path, fake_harbor, ["claude-code"], 1, budget=5.0)
    with pytest.raises(ValueError, match="trials_per_cell"):
        _run(tmp_path, fake_harbor, ["claude-code"], 2, budget=5.0, resume=run_dir)


def test_cli_resume_refuses_an_unknown_run_and_a_different_matrix(
    tmp_path: Path, fake_harbor: Path
) -> None:
    from typer.testing import CliRunner

    from defaultpick.cli import app

    cli = CliRunner()
    base = [str(SCENARIO_DIR), "--agents", "oracle", "--runs-dir", str(tmp_path / "runs")]
    missing = cli.invoke(app, ["run", *base, "--trials", "1", "--seed", "7", "--resume", "nope"])
    assert missing.exit_code == 2
    assert "no run nope" in missing.output
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        1,
        None,
        7,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
        history=[],
    )
    other = cli.invoke(
        app, ["run", *base, "--trials", "2", "--seed", "7", "--resume", run_dir.name]
    )
    assert other.exit_code == 2
    assert "trials_per_cell" in other.output
