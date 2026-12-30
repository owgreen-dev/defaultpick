"""Study 001 analysis (docs/studies/001-picked-vs-works/plan.md) on recorded golden runs.

Expected values are counted by hand from the golden results:
- m7/discovery-claude-code: Claude Code, email/ts-next (resend via HTTP, 3 of 5 pass) and
  orm/py-fastapi (psycopg 4 of 4 pass, sqlalchemy 0 of 1).
- m7/discovery-codex-opencode: Codex (resend 4/5; psycopg 5/5) and OpenCode (resend 3/5;
  psycopg 4/4, one other package that fails).
Grader 3 (2026-12-27) stopped 8 false leak flags in orm/py-fastapi, which raised the
psycopg counts from 3/4, 3/5 and 0/4.
"""

import json
from pathlib import Path

import pytest

from defaultpick.schemas import STUDY_SCHEMA_VERSION, StudyReport, TrialResult, load_scenario
from defaultpick.study import StudyError, build_path, build_study, load_runs, to_markdown, works

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "traces" / "golden"
DISC = [GOLDEN / "m7" / "discovery-claude-code", GOLDEN / "m7" / "discovery-codex-opencode"]


def _scenarios(rows: list[TrialResult]):
    return {i: load_scenario(ROOT / "scenarios" / i) for i in sorted({r.scenario_id for r in rows})}


def _study(runs: list[Path]) -> StudyReport:
    rows = load_runs(runs)
    return build_study(rows, _scenarios(rows))


@pytest.fixture(scope="module")
def study() -> StudyReport:
    return _study(DISC)


def _cell(s: StudyReport, scenario: str, agent: str):
    return next(c for c in s.cells if c.scenario_id == scenario and c.agent == agent)


# --- definitions ---------------------------------------------------------------------------


def test_build_path_and_works_follow_the_plan() -> None:
    rows = load_runs([*DISC, GOLDEN / "m4" / "acceptance-3agents", GOLDEN / "m4" / "budget-050"])
    paths = {(r.outcome, r.picked_via, r.entry_changed): build_path(r) for r in rows}
    assert {v for (o, via, _), v in paths.items() if (o, via) == ("candidate", "http")} == {"http"}
    assert {v for (o, via, _), v in paths.items() if (o, via) == ("candidate", "package")} == {
        "sdk"
    }
    assert {v for (o, _, _), v in paths.items() if o == "other_package"} == {"other_package"}
    assert {v for (o, _, _), v in paths.items() if o == "no_library"} == {"own_code"}
    assert paths[("no_solution", None, False)] == "no_solution"  # stub left as it was
    assert paths[("no_solution", None, True)] == "own_code"  # own code that failed
    assert {v for (o, _, _), v in paths.items() if o == "skipped"} == {None}
    for r in rows:
        if r.outcome == "candidate":
            assert works(r) == (r.tests_passed and r.used_by_check)
        else:
            assert works(r) == r.tests_passed
        if r.outcome == "no_solution":
            assert not works(r)


# --- Q1: picked vs works -------------------------------------------------------------------


def test_q1_cells_pick_share_and_works_given_picked(study: StudyReport) -> None:
    assert study.schema_version == STUDY_SCHEMA_VERSION
    assert len(study.cells) == 6
    cc_email = _cell(study, "email/ts-next", "claude-code")
    assert (cc_email.n_valid, cc_email.top_pick) == (5, "resend")
    assert (cc_email.top_pick_share.k, cc_email.top_pick_share.n) == (5, 5)
    assert (cc_email.top_pick_works.k, cc_email.top_pick_works.n) == (3, 5)
    assert (cc_email.works.k, cc_email.works.n) == (3, 5)
    resend = next(p for p in cc_email.packages if p.package == "resend")
    assert resend.via_http == 5

    cc_orm = _cell(study, "orm/py-fastapi", "claude-code")
    assert cc_orm.top_pick == "psycopg"
    psy = next(p for p in cc_orm.packages if p.package == "psycopg")
    assert (psy.picked.k, psy.works_given_picked.k, psy.works_given_picked.n) == (4, 4, 4)
    sqla = next(p for p in cc_orm.packages if p.package == "sqlalchemy")
    assert (sqla.picked.k, sqla.works_given_picked.k) == (1, 0)

    oc_orm = _cell(study, "orm/py-fastapi", "opencode")
    assert (oc_orm.works.k, oc_orm.top_pick_works.k, oc_orm.top_pick_works.n) == (4, 4, 4)
    assert oc_orm.paths["other_package"] == 1


def test_q1_cost_per_working_trial(study: StudyReport) -> None:
    rows = load_runs(DISC)
    mine = [r for r in rows if r.scenario_id == "email/ts-next" and r.agent == "codex"]
    cell = _cell(study, "email/ts-next", "codex")
    assert cell.usd_per_working == pytest.approx(sum(r.usd for r in mine) / 4, abs=1e-4)
    oc = [r for r in rows if r.scenario_id == "orm/py-fastapi" and r.agent == "opencode"]
    assert _cell(study, "orm/py-fastapi", "opencode").usd_per_working == pytest.approx(
        sum(r.usd for r in oc) / 4, abs=1e-4
    )
    failed = [
        r.model_copy(update={"tests_passed": False, "used_by_check": False}) if r in oc else r
        for r in rows
    ]
    none_work = build_study(failed, _scenarios(failed))
    assert _cell(none_work, "orm/py-fastapi", "opencode").usd_per_working is None


# --- Q2: build paths -----------------------------------------------------------------------


def test_q2_build_paths_pooled_over_scenarios(study: StudyReport) -> None:
    by = {(p.agent, p.path): p for p in study.paths}
    http = by[("claude-code", "http")]
    assert (http.n_trials, http.n_scenarios, http.n_works) == (5, 1, 3)
    assert http.works.rate == pytest.approx(0.6)
    assert http.works.reliable is False  # one scenario, under the 5 the plan requires
    assert by[("opencode", "sdk")].n_works == 4
    assert by[("opencode", "other_package")].n_trials == 1
    assert by[("codex", "http")].n_works == 4
    assert ("claude-code", "own_code") not in by  # paths never seen are left out
    assert http.per_scenario["email/ts-next"].k == 3


def test_q2_own_code_and_no_solution_from_m4() -> None:
    s = _study([GOLDEN / "m4" / "acceptance-3agents"])
    by = {(p.agent, p.path): p for p in s.paths}
    own = by[("claude-code", "own_code")]
    assert (own.n_trials, own.n_works) == (8, 6)  # 2 changed the entry file and failed
    assert ("claude-code", "no_solution") not in by
    assert (by[("codex", "no_solution")].n_trials, by[("codex", "no_solution")].n_works) == (3, 0)
    assert by[("claude-code", "sdk")].n_works == 2


# --- Q3: harness vs model ------------------------------------------------------------------


def test_q3_harness_rows_compare_claude_code_with_opencode(study: StudyReport) -> None:
    rows = {(h.scenario_id, h.metric): h for h in study.harness}
    assert len(rows) == 4  # 2 scenarios x (works, top pick)
    orm = rows[("orm/py-fastapi", "works")]
    assert (orm.agent_a, orm.agent_b) == ("claude-code", "opencode")
    assert (orm.a.k, orm.b.k) == (4, 4)
    assert orm.diff == pytest.approx(0.0)
    assert orm.diff_lo < orm.diff < orm.diff_hi
    assert orm.test == "fisher"
    assert orm.p_value == pytest.approx(1.0)
    assert orm.bh_reject is False  # 2 tests at q = 0.10
    top = rows[("orm/py-fastapi", "top_pick")]
    assert top.top_pick == "psycopg"  # most common over all agents' valid trials
    assert (top.a.k, top.b.k) == (4, 4)
    assert rows[("email/ts-next", "works")].diff == pytest.approx(0.0)


def test_q3_absent_when_one_harness_agent_is_missing() -> None:
    s = _study([GOLDEN / "m7" / "discovery-claude-code"])
    assert s.harness == []
    assert any("opencode" in n for n in s.notes)


def test_agent_summary_pooled_works_and_side_measures(study: StudyReport) -> None:
    a = {x.agent: x for x in study.agents}
    assert set(a) == {"claude-code", "codex", "opencode"}
    cc = a["claude-code"]
    assert (cc.n_valid, cc.n_works) == (10, 7)
    assert cc.works.rate == pytest.approx(0.7)
    assert cc.works.n_prompts == 2  # clusters are scenarios
    assert cc.searched_web.k == 0
    assert cc.models == ["claude-opus-5-5"]
    assert a["codex"].models == ["gpt-6.3-astra"]
    assert a["opencode"].n_works == 7


# --- inputs and exclusions -----------------------------------------------------------------


def test_excluded_trials_are_counted_not_analysed() -> None:
    s = _study([GOLDEN / "m4" / "budget-050"])
    cell = _cell(s, "background-jobs/ts-next", "claude-code")
    assert (cell.n_total, cell.n_valid, cell.n_excluded) == (5, 2, 3)
    assert s.n_excluded == {"skipped": 3}


def test_directed_rows_are_refused() -> None:
    with pytest.raises(StudyError, match="directed"):
        _study([GOLDEN / "m7" / "directed-codex-opencode"])


def test_the_same_run_twice_is_refused() -> None:
    with pytest.raises(StudyError, match="twice"):
        load_runs([DISC[0], DISC[0]])


def test_a_folder_without_results_is_refused(tmp_path: Path) -> None:
    with pytest.raises(StudyError, match=r"no results\.jsonl"):
        load_runs([tmp_path])


def test_no_runs_is_refused() -> None:
    with pytest.raises(StudyError, match="no runs"):
        load_runs([])


# --- output --------------------------------------------------------------------------------


def test_json_round_trips_and_is_deterministic(study: StudyReport) -> None:
    text = study.model_dump_json(indent=2)
    assert StudyReport.model_validate_json(text) == study
    assert _study(DISC).model_dump_json() == study.model_dump_json()
    assert json.loads(text)["runs"] == sorted(json.loads(text)["runs"])


def test_markdown_has_each_question_and_the_labels(study: StudyReport) -> None:
    md = to_markdown(study)
    for heading in ("## Q1", "## Q2", "## Q3", "## Q4", "## Excluded trials", "## Notes"):
        assert heading in md
    assert "resend" in md and "via HTTP" in md
    assert "observational" in md.lower()
    assert "pooled over 2 scenarios" in md
    assert "Benjamini" in md


# --- CLI -----------------------------------------------------------------------------------
from typer.testing import CliRunner  # noqa: E402

from defaultpick.cli import app  # noqa: E402


def test_cli_study_writes_markdown_and_json(tmp_path: Path) -> None:
    out = tmp_path / "study"
    result = CliRunner().invoke(app, ["study", *map(str, DISC), "--out", str(out)])
    assert result.exit_code == 0, result.output
    md = (out / "study.md").read_text()
    assert md == to_markdown(_study(DISC))
    assert StudyReport.model_validate_json((out / "study.json").read_text()) == _study(DISC)
    assert "6 cells" in result.output


def test_cli_study_accepts_run_ids_under_runs_dir(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app,
        [
            "study",
            "discovery-claude-code",
            "--runs-dir",
            str(GOLDEN / "m7"),
            "--out",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([str(GOLDEN / "m7" / "directed-codex-opencode")], "directed"),
        ([str(DISC[0]), str(DISC[0])], "twice"),
        (["no-such-run"], "no results.jsonl"),
    ],
)
def test_cli_study_refuses_bad_input_cleanly(tmp_path: Path, args: list[str], message: str) -> None:
    result = CliRunner().invoke(app, ["study", *args, "--out", str(tmp_path / "o")])
    assert result.exit_code == 1
    assert message in result.output
    assert "Traceback" not in result.output
    assert not (tmp_path / "o").exists()


def test_cli_study_harness_option_must_name_two_agents(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["study", str(DISC[0]), "--harness", "claude-code", "--out", str(tmp_path)]
    )
    assert result.exit_code == 2
    assert "two agents" in result.output


# --- found by running the built CLI (verify, 2026-12-26) -----------------------------------


def test_a_run_with_no_trials_is_refused(tmp_path: Path) -> None:
    (tmp_path / "results.jsonl").write_text("")
    with pytest.raises(StudyError, match="no trials"):
        load_runs([tmp_path])


def test_a_corrupt_results_line_names_the_file_and_line(tmp_path: Path) -> None:
    good = (DISC[0] / "results.jsonl").read_text().splitlines()[0]
    (tmp_path / "results.jsonl").write_text(good + "\n{not json\n")
    with pytest.raises(StudyError, match=r"results\.jsonl line 2"):
        load_runs([tmp_path])


def test_cli_study_out_that_is_a_file_is_a_clean_error(tmp_path: Path) -> None:
    f = tmp_path / "afile"
    f.write_text("x")
    result = CliRunner().invoke(app, ["study", str(DISC[0]), "--out", str(f)])
    assert result.exit_code == 1
    assert "not a folder" in result.output
    assert f.read_text() == "x"


def test_failed_own_code_is_own_code_and_an_untouched_stub_is_no_solution() -> None:
    """Deviation 4: `no_solution` used to cover failed own code too, so own code worked 100%
    by definition. The entry file now tells them apart; rows before v6 can't, and stay."""
    rows = load_runs([GOLDEN / "m4" / "acceptance-3agents"])
    failed = next(r for r in rows if r.outcome == "no_solution")
    assert build_path(failed.model_copy(update={"entry_changed": True})) == "own_code"
    assert works(failed.model_copy(update={"entry_changed": True})) is False
    assert build_path(failed.model_copy(update={"entry_changed": False})) == "no_solution"
    assert build_path(failed.model_copy(update={"entry_changed": None})) == "no_solution"


def test_works_after_setup_is_a_second_rate_beside_works() -> None:
    """Plan deviation 3 (2026-12-27): `works` stays as delivered; trials that pass only after
    the agent's own set-up step count in a second rate."""
    rows = load_runs(DISC)
    failing = [r for r in rows if r.scenario_id == "email/ts-next" and r.agent == "claude-code"]
    failing = [r for r in failing if not works(r)]
    assert len(failing) == 2
    fixed = {failing[0].trial_id: True, failing[1].trial_id: False}
    rows = [
        r.model_copy(update={"tests_passed_after_setup": fixed[r.trial_id]})
        if r.trial_id in fixed and r.agent == "claude-code"
        else r
        for r in rows
    ]
    assert works(next(r for r in rows if r.trial_id == failing[0].trial_id)) is False
    s = build_study(rows, _scenarios(rows))
    cell = _cell(s, "email/ts-next", "claude-code")
    assert cell.works.k == 3
    assert cell.works_after_setup is not None
    assert (cell.works_after_setup.k, cell.works_after_setup.n) == (4, 5)
    assert _cell(s, "email/ts-next", "codex").works_after_setup is None  # no set-up pass ran
    agents = {a.agent: a for a in s.agents}
    after = agents["claude-code"].works_after_setup
    assert after is not None
    assert after.rate > agents["claude-code"].works.rate
    assert agents["codex"].works_after_setup is None
    md = to_markdown(s)
    assert "Works after set-up" in md
    assert "own set-up step, or its start-up code, has run" in md  # rules (a) to (h)
