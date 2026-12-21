"""CLI and terminal report tests (fake harbor, no Docker, no agents)."""

import os
from pathlib import Path

from rich.console import Console
from typer.testing import CliRunner

from stackpicks.cli import app
from stackpicks.report import render_summary, render_table
from stackpicks.run.runner import run
from stackpicks.schemas import TrialResult, load_scenario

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
