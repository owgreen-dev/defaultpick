"""CLI for M6: `defaultpick report` and `defaultpick compare` on golden runs (no Docker)."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from defaultpick.cli import app
from defaultpick.report.compare import compare_runs
from defaultpick.report.model import build_report
from defaultpick.report.render import compare_to_markdown, to_markdown
from defaultpick.schemas import TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
M4 = ROOT / "traces" / "golden" / "m4" / "acceptance-3agents"
CODEX_HTTP = ROOT / "traces" / "golden" / "m4" / "codex-http"
JOBS = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
runner = CliRunner()


def _rows(d: Path) -> list[TrialResult]:
    return [
        TrialResult.model_validate_json(x)
        for x in (d / "results.jsonl").read_text().splitlines()
        if x.strip()
    ]


def test_report_markdown_from_a_run_directory() -> None:
    res = runner.invoke(app, ["report", str(M4), "--format", "markdown"])
    assert res.exit_code == 0, res.output
    assert res.output == to_markdown(build_report(_rows(M4), {JOBS.id: JOBS}))


def test_report_by_run_id_under_runs_dir(tmp_path: Path) -> None:
    run = tmp_path / "2026-01-01T00-00-00Z-abcd"
    run.mkdir()
    (run / "results.jsonl").write_text((M4 / "results.jsonl").read_text())
    res = runner.invoke(app, ["report", run.name, "--runs-dir", str(tmp_path), "--format", "json"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["n_rows"] == 30


def test_report_writes_to_out_file(tmp_path: Path) -> None:
    out = tmp_path / "r" / "report.html"
    res = runner.invoke(app, ["report", str(M4), "--format", "html", "--out", str(out)])
    assert res.exit_code == 0, res.output
    assert out.read_text().startswith("<!DOCTYPE html>")
    assert str(out) in res.output


def test_report_terminal_is_the_default() -> None:
    res = runner.invoke(app, ["report", str(M4)])
    assert res.exit_code == 0, res.output
    assert "background-jobs · ts-next · claude-code" in res.output


def test_badge_needs_scenario_and_package(tmp_path: Path) -> None:
    res = runner.invoke(app, ["report", str(M4), "--format", "badge"])
    assert res.exit_code == 2
    assert "--scenario" in res.output and "--package" in res.output
    out = tmp_path / "badge.json"
    res = runner.invoke(
        app,
        [
            "report",
            str(M4),
            "--format",
            "badge",
            "--scenario",
            "background-jobs/ts-next",
            "--package",
            "croner",
            "--out",
            str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(out.read_text())["message"] == "23% ± 41"


def test_badge_errors_are_clean() -> None:
    res = runner.invoke(
        app,
        [
            "report",
            str(M4),
            "--format",
            "badge",
            "--scenario",
            "background-jobs/ts-next",
            "--package",
            "left-pad",
        ],
    )
    assert res.exit_code == 2
    assert "not a candidate" in res.output


def test_missing_run_is_a_clean_error(tmp_path: Path) -> None:
    res = runner.invoke(app, ["report", "nope", "--runs-dir", str(tmp_path)])
    assert res.exit_code == 2
    assert "no results.jsonl" in res.output


def test_compare_markdown() -> None:
    before = [r for r in _rows(M4) if r.agent == "codex"]
    expected = compare_to_markdown(compare_runs(before, _rows(CODEX_HTTP), {JOBS.id: JOBS}))
    # compare matches cells by scenario and agent; the M4 run also has claude-code and
    # opencode, which appear as "only in A".
    res = runner.invoke(app, ["compare", str(M4), str(CODEX_HTTP), "--format", "markdown"])
    assert res.exit_code == 0, res.output
    assert "## background-jobs · ts-next · codex" in res.output
    assert "Only in A (not compared): background-jobs/ts-next · claude-code" in res.output
    assert expected.split("## ")[1] in res.output  # the codex section is identical


def _write_run(path: Path, rows: list[TrialResult]) -> Path:
    path.mkdir(parents=True)
    (path / "results.jsonl").write_text("".join(r.model_dump_json() + "\n" for r in rows))
    return path


def test_compare_fail_on_regression(tmp_path: Path) -> None:
    base = _rows(M4)[0]

    def rows(run: str, passed: bool) -> list[TrialResult]:
        upd = {"run_id": run, "tests_passed": passed, "outcome": "no_library", "picked": None}
        return [base.model_copy(update=upd) for _ in range(20)]

    a = _write_run(tmp_path / "a", rows("a", True))
    b = _write_run(tmp_path / "b", rows("b", False))
    res = runner.invoke(app, ["compare", str(a), str(b)])
    assert res.exit_code == 0, res.output  # reported, not failed, by default
    assert "Regressions: 1" in res.output
    res = runner.invoke(app, ["compare", str(a), str(b), "--fail-on-regression"])
    assert res.exit_code == 1
    res = runner.invoke(app, ["compare", str(a), str(a), "--fail-on-regression"])
    assert res.exit_code == 0


def test_compare_json_and_thresholds(tmp_path: Path) -> None:
    out = tmp_path / "cmp.json"
    res = runner.invoke(
        app,
        [
            "compare",
            str(M4),
            str(CODEX_HTTP),
            "--format",
            "json",
            "--min-drop",
            "0.2",
            "--q",
            "0.05",
            "--out",
            str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(out.read_text())
    assert (data["min_drop"], data["q"]) == (0.2, 0.05)


def test_compare_terminal_lists_unmatched_cells() -> None:
    res = runner.invoke(app, ["compare", str(M4), str(CODEX_HTTP)])
    assert res.exit_code == 0, res.output
    assert "Only in A (not compared): background-jobs/ts-next · claude-code" in res.output
