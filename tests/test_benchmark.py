"""Benchmark export (M7): report cells as github-action-benchmark `customBiggerIsBetter` data.

Format (its README): a JSON list of {name, unit, value, range?, extra?}. Names must stay
stable between runs, since the history is keyed by name.
"""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from defaultpick.cli import app
from defaultpick.report.benchmark import to_benchmark
from defaultpick.report.model import build_report
from defaultpick.schemas import TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
M4 = ROOT / "traces" / "golden" / "m4" / "acceptance-3agents"
JOBS = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")


def _m4_rows() -> list[TrialResult]:
    return [
        TrialResult.model_validate_json(x) for x in (M4 / "results.jsonl").read_text().splitlines()
    ]


def test_entries_have_the_custom_format() -> None:
    entries = to_benchmark(build_report(_m4_rows(), {JOBS.id: JOBS}))
    assert entries
    for e in entries:
        assert set(e) == {"name", "unit", "value", "range", "extra"}
        assert e["unit"] == "%"
        assert 0 <= e["value"] <= 100
        assert e["range"].startswith("± ")
    names = [e["name"] for e in entries]
    assert len(names) == len(set(names))


def test_one_tests_passed_entry_per_cell_and_picks_per_active_package() -> None:
    rep = build_report(_m4_rows(), {JOBS.id: JOBS})
    entries = {e["name"]: e for e in to_benchmark(rep)}
    assert "background-jobs/ts-next · codex · tests passed" in entries
    assert "background-jobs/ts-next · all agents · tests passed" in entries
    oc = entries["background-jobs/ts-next · opencode · croner picked"]
    assert oc["value"] == 50.0  # 5 of 10 (M6 walkthrough)
    assert "5/10" in oc["extra"]
    assert "background-jobs/ts-next · opencode · croner correct use" in entries


def test_directed_cells_are_named_by_target() -> None:
    rows = [r.model_copy(update={"target": "croner"}) for r in _m4_rows()]
    names = [e["name"] for e in to_benchmark(build_report(rows, {JOBS.id: JOBS}))]
    assert "background-jobs/ts-next · opencode · directed: croner · croner correct use" in names
    assert all("directed: croner" in n for n in names)


def test_cells_without_valid_trials_are_left_out() -> None:
    rows = [r.model_copy(update={"outcome": "infra_error"}) for r in _m4_rows()]
    assert to_benchmark(build_report(rows, {JOBS.id: JOBS})) == []


def test_cli_report_format_benchmark(tmp_path: Path) -> None:
    out = tmp_path / "bench.json"
    res = CliRunner().invoke(app, ["report", str(M4), "--format", "benchmark", "--out", str(out)])
    assert res.exit_code == 0, res.output
    data = json.loads(out.read_text())
    assert isinstance(data, list) and data
    assert data == to_benchmark(build_report(_m4_rows(), {JOBS.id: JOBS}))
