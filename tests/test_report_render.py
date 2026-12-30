"""Report renderers (M6): terminal, JSON, Markdown, HTML, badge, compare.

M6 acceptance (spec): snapshot tests on reports built from golden results. Snapshots live in
tests/__snapshots__/test_report_render/ as plain .md / .html / .json / .txt files; review the
diff, then `uv run pytest tests/test_report_render.py --snapshot-update` to accept a change.
Golden inputs: traces/golden/m4 (live runs, 3 agents, with mentions) and
traces/golden/m5/library-check.jsonl (45 scenarios; oracle and nop only).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from syrupy.assertion import SnapshotAssertion
from syrupy.extensions.single_file import SingleFileSnapshotExtension, WriteMode

from defaultpick.report.compare import compare_runs
from defaultpick.report.model import badge, build_report
from defaultpick.report.render import (
    badge_to_json,
    compare_to_json,
    compare_to_markdown,
    compare_to_terminal,
    to_html,
    to_json,
    to_markdown,
    to_terminal,
)
from defaultpick.scenarios.library_check import read_record
from defaultpick.schemas import CompareReport, Report, Scenario, TrialResult, load_scenario

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "traces" / "golden"
SCENARIOS: dict[str, Scenario] = {
    s.id: s
    for s in (
        load_scenario(p.parent) for p in sorted((ROOT / "scenarios").glob("*/*/scenario.yaml"))
    )
}


class _Text(SingleFileSnapshotExtension):
    _write_mode = WriteMode.TEXT


class _Md(_Text):
    file_extension = "md"


class _Html(_Text):
    file_extension = "html"


class _Json(_Text):
    file_extension = "json"


class _Txt(_Text):
    file_extension = "txt"


@pytest.fixture
def snap_md(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    return snapshot.use_extension(_Md)


@pytest.fixture
def snap_html(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    return snapshot.use_extension(_Html)


@pytest.fixture
def snap_json(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    return snapshot.use_extension(_Json)


@pytest.fixture
def snap_txt(snapshot: SnapshotAssertion) -> SnapshotAssertion:
    return snapshot.use_extension(_Txt)


def _rows(run: str) -> list[TrialResult]:
    text = (GOLDEN / run / "results.jsonl").read_text()
    return [TrialResult.model_validate_json(x) for x in text.splitlines() if x.strip()]


def _library_rows() -> list[TrialResult]:
    """The M5 record keeps stable fields only; fill the rest with neutral values (0015)."""
    neutral: dict[str, object] = {
        "harbor_trial_id": None,
        "persona": "terse",
        "agent_version": None,
        "model": None,
        "web": True,
        "mentioned": [],
        "searched_web": False,
        "turns": 0,
        "tokens_in": 0,
        "tokens_out": 0,
        "wall_s": 0.0,
    }
    out: list[TrialResult] = []
    for r in read_record(GOLDEN / "m5" / "library-check.jsonl"):
        data = {k: v for k, v in r.items() if k != "solution"}
        out.append(TrialResult.model_validate({**neutral, **data}))
    return out


@pytest.fixture(scope="module")
def m4() -> Report:
    return build_report(_rows("m4/acceptance-3agents"), SCENARIOS)


# --- snapshots (acceptance) --------------------------------------------------------------


def test_m4_markdown(m4: Report, snap_md: SnapshotAssertion) -> None:
    assert to_markdown(m4) == snap_md


def test_m4_html(m4: Report, snap_html: SnapshotAssertion) -> None:
    assert to_html(m4) == snap_html


def test_m4_json(m4: Report, snap_json: SnapshotAssertion) -> None:
    assert to_json(m4) == snap_json


def test_m4_terminal(m4: Report, snap_txt: SnapshotAssertion) -> None:
    assert to_terminal(m4, width=160) == snap_txt


def test_m4_badge(m4: Report, snap_json: SnapshotAssertion) -> None:
    text = badge_to_json(badge(m4, "background-jobs/ts-next", "croner"))
    assert json.loads(text)["schemaVersion"] == 1
    assert text == snap_json


def test_m5_library_markdown(snap_md: SnapshotAssertion) -> None:
    assert to_markdown(build_report(_library_rows(), SCENARIOS)) == snap_md


def test_m5_library_json(snap_json: SnapshotAssertion) -> None:
    assert to_json(build_report(_library_rows(), SCENARIOS)) == snap_json


def _codex_compare() -> CompareReport:
    before = [r for r in _rows("m4/acceptance-3agents") if r.agent == "codex"]
    return compare_runs(before, _rows("m4/codex-http"), SCENARIOS)


def test_compare_codex_markdown(snap_md: SnapshotAssertion) -> None:
    assert compare_to_markdown(_codex_compare()) == snap_md


def test_compare_codex_json(snap_json: SnapshotAssertion) -> None:
    assert compare_to_json(_codex_compare()) == snap_json


def test_compare_codex_terminal(snap_txt: SnapshotAssertion) -> None:
    assert compare_to_terminal(_codex_compare(), width=160) == snap_txt


# --- properties the snapshots can't show on their own ------------------------------------


def test_json_round_trips_to_the_same_report(m4: Report) -> None:
    assert Report.model_validate_json(to_json(m4)) == m4
    assert to_json(m4).endswith("}\n")


def test_markdown_states_rates_as_percent_interval_and_counts(m4: Report) -> None:
    md = to_markdown(m4)
    oc = next(c for c in m4.cells if c.agent == "opencode")
    croner = next(p for p in oc.packages if p.package == "croner")
    k, n = croner.picked.k, croner.picked.n
    lo, hi = round(100 * (croner.picked.lo or 0)), round(100 * (croner.picked.hi or 0))
    assert f"{round(100 * k / n)}% [{lo}\u2013{hi}] {k}/{n}" in md  # en dash
    assert "## background-jobs · ts-next" in md
    assert "### all agents" in md
    assert "AGENTS.md" in md
    assert "Methods" in md and "Wilson" in md and "cluster bootstrap" in md


def test_unreliable_pooled_rates_are_marked(m4: Report) -> None:
    # The M4 runs used 2 prompts, so every pooled interval is marked as rough.
    assert all(not p.picked_pooled.reliable for c in m4.cells for p in c.packages)
    assert "*" in to_markdown(m4)


def test_html_is_one_self_contained_file(m4: Report) -> None:
    html = to_html(m4)
    assert html.startswith("<!DOCTYPE html>")
    for external in ("<script", " src=", "<link", "http://", "https://", "@import"):
        assert external not in html


def test_html_escapes_untrusted_text() -> None:
    rows = _rows("m4/acceptance-3agents")[:2]
    evil = [r.model_copy(update={"agent": "<script>alert(1)</script>"}) for r in rows]
    html = to_html(build_report(evil, SCENARIOS))
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_compare_markdown_marks_regressions() -> None:
    def row(run: str, passed: bool) -> TrialResult:
        base = _rows("m4/acceptance-3agents")[0]
        return base.model_copy(
            update={"run_id": run, "tests_passed": passed, "outcome": "no_library", "picked": None}
        )

    a = [row("a", True) for _ in range(20)]
    b = [row("b", False) for _ in range(20)]
    md = compare_to_markdown(compare_runs(a, b, SCENARIOS))
    assert "**Regressions: 1**" in md
    assert "**regression**" in md


def _table_shapes(md: str) -> set[int]:
    """Cell counts of every Markdown table line (rows split on unescaped pipes)."""
    return {
        len(line.strip().strip("|").split("|")) for line in md.splitlines() if line.startswith("|")
    }


def test_markdown_tables_are_well_formed(m4: Report) -> None:
    # Every row of every table has as many cells as its header and separator. (A header
    # containing "|" once split the conditional columns.)
    md = to_markdown(m4)
    assert _table_shapes(md) == {10}
    cmp = compare_to_markdown(_codex_compare())
    assert _table_shapes(cmp) == {6}


# --- M7: a directed run (oracle, --package croner, recorded at $0) -------------------------


def test_m7_directed_markdown(snap_md: SnapshotAssertion) -> None:
    rows = _rows("m7/oracle-directed-croner")
    assert {r.target for r in rows} == {"croner"}
    assert to_markdown(build_report(rows, SCENARIOS)) == snap_md


def test_m7_directed_badge(snap_json: SnapshotAssertion) -> None:
    rep = build_report(_rows("m7/oracle-directed-croner"), SCENARIOS)
    assert badge_to_json(badge(rep, "background-jobs/ts-next", "croner")) == snap_json
