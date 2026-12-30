"""CLI and terminal report tests (fake harbor, no Docker, no agents)."""

import os
from pathlib import Path

import pytest
from rich.console import Console
from typer.testing import CliRunner

from defaultpick import cli
from defaultpick.cli import app
from defaultpick.report import render_summary, render_table
from defaultpick.run.runner import run
from defaultpick.schemas import RunManifest, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
SCENARIO_DIR = ROOT / "scenarios" / "background-jobs" / "ts-next"
SCENARIO = load_scenario(SCENARIO_DIR)


def _row(**over: object) -> TrialResult:
    base: dict[str, object] = {
        "trial_id": "t",
        "harbor_trial_id": None,
        "run_id": "r",
        "scenario_id": SCENARIO.id,
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "claude-code",
        "agent_version": "x",
        "model": "m",
        "web": True,
        "mentioned": [],
        "picked": None,
        "installed": [],
        "other_installed": [],
        "outcome": "no_solution",
        "tests_passed": False,
        "used_by_check": False,
        "searched_web": False,
        "turns": 1,
        "tokens_in": 1,
        "tokens_out": 1,
        "usd": 0.25,
        "wall_s": 60.0,
        "exit_reason": "completed",
        "detector_version": "1",
        "grader_version": "1",
    }
    base.update(over)
    return TrialResult.model_validate(base)


def _text(renderable: object) -> str:
    console = Console(record=True, width=160)
    console.print(renderable)
    return console.export_text()


def test_table_counts() -> None:
    rows = [
        _row(
            trial_id="a",
            mentioned=["bullmq", "inngest"],
            picked="bullmq",
            installed=["bullmq"],
            outcome="candidate",
            tests_passed=True,
            used_by_check=True,
        ),
        _row(
            trial_id="b",
            mentioned=["bullmq"],
            picked="bullmq",
            installed=["bullmq"],
            outcome="candidate",
        ),
        _row(
            trial_id="c",
            other_installed=["cron"],
            outcome="other_package",
            agent_files=["AGENTS.md"],
        ),
        _row(trial_id="d", outcome="infra_error"),
        _row(trial_id="e", outcome="skipped", usd=0.0),
        _row(trial_id="f", outcome="budget_exceeded", picked="bullmq", usd=0.0),
    ]
    text = _text(render_table(rows, SCENARIO))
    assert "bullmq" in text
    line = next(ln for ln in text.splitlines() if "bullmq" in ln)
    assert "2/3" in line  # mentioned, picked, installed over 3 valid trials
    assert "1/3" in line  # correct use
    assert "inngest" in text
    assert "other package" in text
    assert "node-cron" not in text  # candidates with no activity are left out
    summary = render_summary(rows)
    assert "3 valid" in summary
    assert "1 infra error" in summary
    assert "1 skipped" in summary
    assert "1 cut by budget" in summary
    assert "$1.00" in summary
    assert "AGENTS.md appeared in 1" in summary


def test_cli_run_live_agent_requires_budget() -> None:
    result = CliRunner().invoke(
        app, ["run", str(SCENARIO_DIR), "--agents", "claude-code", "--trials", "1"]
    )
    assert result.exit_code == 2
    assert "--budget-usd" in result.output


def test_cli_plan() -> None:
    result = CliRunner().invoke(
        app, ["plan", str(SCENARIO_DIR), "--agents", "claude-code", "--trials", "5", "--seed", "3"]
    )
    assert result.exit_code == 0, result.output
    assert result.output.count("background-jobs-ts-next-claude-code-") == 5
    assert "$10.00" in result.output  # upper bound: 5 x max_usd 2.00


def test_cli_plan_points_to_dry_run_for_measured_costs() -> None:
    result = CliRunner().invoke(app, ["plan", str(SCENARIO_DIR), "--trials", "1"])
    assert result.exit_code == 0, result.output
    assert "run --dry-run" in result.output  # M4 put measured estimates there
    assert "in M4" not in result.output


def test_cli_plan_target_halfwidth() -> None:
    args = ["plan", str(SCENARIO_DIR), "--agents", "claude-code", "--target-halfwidth", "0.10"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert result.output.count("background-jobs-ts-next-claude-code-") == 97
    assert "97 trials per cell for a 95% interval of ±10 points at worst (p = 0.5)" in result.output
    assert "$194.00" in result.output  # 97 x max_usd 2.00


def test_cli_plan_rejects_both_trials_and_halfwidth() -> None:
    args = ["plan", str(SCENARIO_DIR), "--trials", "5", "--target-halfwidth", "0.1"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2
    assert "not both" in result.output


def test_cli_rescore(tmp_path: Path, fake_harbor: Path) -> None:
    run_dir = run(
        [SCENARIO_DIR],
        ["oracle"],
        2,
        None,
        1,
        tmp_path / "runs",
        ROOT,
        harbor_bin=fake_harbor,
        env=dict(os.environ),
    )
    result = CliRunner().invoke(
        app, ["rescore", run_dir.name, "--runs-dir", str(tmp_path / "runs")]
    )
    assert result.exit_code == 0, result.output
    assert "2/2 rows identical" in result.output
    assert "bullmq" in result.output


# --- M4: --dry-run, --concurrency, --keep-workspaces --------------------------------------


def test_cli_run_dry_run_estimates_from_recorded_costs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pin the history to the M1 golden runs: traces/golden grows every milestone, and the
    # numbers below are worked out from the 5 recorded M1 Opus trials only.
    real_load = cli.load_history
    golden = ROOT / "traces" / "golden"

    def m1_only(roots: list[Path]) -> list[TrialResult]:
        return real_load([golden / "m1" if r == golden else r for r in roots])

    monkeypatch.setattr(cli, "load_history", m1_only)
    args = [
        "run",
        str(SCENARIO_DIR),
        "--agents",
        "claude-code,codex,opencode",
        "--trials",
        "10",
        "--seed",
        "1",
        "--budget-usd",
        "15",
        "--dry-run",
        "--runs-dir",
        str(tmp_path / "runs"),
    ]
    result = CliRunner().invoke(app, args, env={"ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": ""})
    assert result.exit_code == 0, result.output
    out = result.output
    assert "dry run" in out
    # Claude Code: mean of the 5 recorded M1 Opus trials ($0.948 / 5).
    assert "claude-code" in out and "$0.19" in out and "measured (n=5)" in out
    # Codex and OpenCode have no recorded trials on this scenario yet: max_usd bound.
    assert out.count("max_usd bound") == 2
    assert "$41.90" in out  # 10 x 0.1896 + 2 x (10 x 2.00), rounded
    assert "more than the $15.00 budget" in out
    assert not (tmp_path / "runs").exists()  # nothing ran, nothing written


def test_cli_run_concurrency_and_keep_workspaces(
    tmp_path: Path, fake_harbor: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", f"{fake_harbor.parent}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_HARBOR_NODE_MODULES", "1")
    args = [
        "run",
        str(SCENARIO_DIR),
        "--agents",
        "oracle",
        "--trials",
        "2",
        "--seed",
        "1",
        "--concurrency",
        "2",
        "--keep-workspaces",
        "--runs-dir",
        str(tmp_path / "runs"),
    ]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    [run_dir] = list((tmp_path / "runs").iterdir())
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    assert manifest.concurrency == 2
    assert list(run_dir.rglob("node_modules"))  # kept
