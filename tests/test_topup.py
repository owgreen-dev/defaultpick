"""The top-up rule of study 002 (docs/studies/002-picks-and-use/plan.md): a cell is unclear
when the Wilson lower bound of its top pick is below the upper bound of the next one."""

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from scipy.stats import binomtest  # pyright: ignore
from typer.testing import CliRunner

from defaultpick.cli import app
from defaultpick.schemas import TrialResult
from defaultpick.study import StudyError, load_runs
from defaultpick.topup import plan_topup

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "traces" / "golden"
BASE = load_runs([GOLDEN / "m7" / "discovery-claude-code"])[0]
runner = CliRunner()


def _cell(
    picks: Sequence[str], scenario: str = "email/ts-next", agent: str = "codex", usd: float = 0.2
) -> list[TrialResult]:
    """One row per label: a candidate name, own_code, other_package, no_solution or an
    excluded outcome."""
    outcomes = {
        "own_code": "no_library",
        "other_package": "other_package",
        "no_solution": "no_solution",
        "infra_error": "infra_error",
        "skipped": "skipped",
    }
    return [
        BASE.model_copy(
            update={
                "trial_id": f"{scenario}-{agent}-{i}",
                "run_id": "r1",
                "scenario_id": scenario,
                "agent": agent,
                "model": "gpt-6.3-astra",  # as recorded: no provider
                "outcome": outcomes.get(p, "candidate"),
                "picked": None if p in outcomes else p,
                "entry_changed": False,
                "usd": usd,
            }
        )
        for i, p in enumerate(picks)
    ]


def test_a_dominant_pick_is_clear_and_a_split_is_unclear() -> None:
    clear = _cell(["resend"] * 9 + ["own_code"])
    split = _cell(["resend"] * 6 + ["own_code"] * 4, scenario="email/go-chi")
    p = plan_topup([*clear, *split])
    assert [(c.scenario_id, c.agent) for c in p.selected] == [("email/go-chi", "codex")]
    c = p.selected[0]
    assert (c.top, c.top_k, c.runner_up, c.runner_up_k, c.n_valid) == (
        "resend", 6, "own_code", 4, 10,
    )  # fmt: skip
    assert p.n_cells == 2


def test_a_cell_with_one_label_is_compared_with_zero() -> None:
    assert plan_topup(_cell(["resend"] * 10)).selected == []
    # 2 of 2 says little: the lower bound (34%) is below the upper bound of 0 of 2 (66%).
    [c] = plan_topup(_cell(["resend"] * 2)).selected
    assert (c.runner_up, c.runner_up_k) == (None, 0)


def test_excluded_trials_do_not_count_and_a_cell_without_valid_trials_is_listed_apart() -> None:
    rows = _cell(["resend"] * 7 + ["infra_error"] * 3)
    assert plan_topup(rows).selected == []
    p = plan_topup(_cell(["infra_error", "skipped"]))
    assert (p.selected, p.no_valid) == ([], [("email/ts-next", "codex")])


def test_a_cell_is_topped_up_only_once() -> None:
    p = plan_topup(_cell(["resend"] * 11 + ["own_code"] * 9))
    assert p.selected == []
    assert [c.scenario_id for c in p.already] == ["email/ts-next"]


def test_largest_overlap_first_and_the_cap_leaves_the_rest() -> None:
    a = _cell(["resend"] * 7 + ["own_code"] * 3, scenario="a/x")
    b = _cell(["resend"] * 5 + ["own_code"] * 5, scenario="b/x")
    c = _cell(["resend"] * 6 + ["own_code"] * 4, scenario="c/x")
    p = plan_topup([*a, *b, *c])
    assert [x.scenario_id for x in p.selected] == ["b/x", "c/x", "a/x"]
    assert p.usd == pytest.approx(6.0)
    p = plan_topup([*a, *b, *c], cap_usd=4.0)  # exactly two cells of 10 x $0.20
    assert [x.scenario_id for x in p.selected] == ["b/x", "c/x"]
    assert [x.scenario_id for x in p.over_cap] == ["a/x"]


def test_a_cheap_cell_does_not_jump_the_queue() -> None:
    big = _cell(["resend"] * 5 + ["own_code"] * 5, scenario="a/x", usd=1.0)
    small = _cell(["resend"] * 6 + ["own_code"] * 4, scenario="b/x", usd=0.01)
    p = plan_topup([*big, *small], cap_usd=5.0)
    assert p.selected == []
    assert [x.scenario_id for x in p.over_cap] == ["a/x", "b/x"]


def test_directed_rows_and_mixed_models_are_refused() -> None:
    rows = _cell(["resend"] * 5)
    with pytest.raises(StudyError, match="directed"):
        plan_topup([r.model_copy(update={"target": "resend"}) for r in rows])
    other = rows[0].model_copy(update={"model": "older", "trial_id": "z"})
    with pytest.raises(StudyError, match="more than one model"):
        plan_topup([*rows, other])


@given(st.lists(st.sampled_from(["resend", "own_code", "other_package"]), min_size=1, max_size=10))
def test_the_rule_matches_the_wilson_bounds(picks: list[str]) -> None:
    counts = [*sorted((picks.count(x) for x in set(picks)), reverse=True), 0]
    n = len(picks)
    top: Any = binomtest(counts[0], n)  # scipy's own Wilson interval, not ours
    runner_up: Any = binomtest(counts[1], n)
    lo = float(top.proportion_ci(0.95, "wilson").low)
    hi = float(runner_up.proportion_ci(0.95, "wilson").high)
    assert bool(plan_topup(_cell(picks)).selected) == (lo < hi)


def _write(tmp_path: Path, rows: Sequence[TrialResult]) -> Path:
    d = tmp_path / "r1"
    d.mkdir()
    (d / "results.jsonl").write_text("".join(r.model_dump_json() + "\n" for r in rows))
    return d


def test_cli_prints_the_cells_and_one_command_per_agent(tmp_path: Path) -> None:
    split = ["resend"] * 6 + ["own_code"] * 4
    d = _write(
        tmp_path,
        [*_cell(split), *_cell(split, "email/go-chi"), *_cell(split, agent="opencode")],
    )
    r = runner.invoke(app, ["topup", str(d)])
    assert r.exit_code == 0, r.output
    assert "3 of 3 cells unclear" in r.output
    assert "resend 6/10 vs own_code 4/10" in r.output
    assert (
        "defaultpick run scenarios/email/go-chi scenarios/email/ts-next --agents codex "
        "--model openai/gpt-6.3-astra --trials 10" in r.output
    )
    assert "--agents opencode" in r.output


def test_cli_with_nothing_unclear_or_a_bad_path(tmp_path: Path) -> None:
    d = _write(tmp_path, _cell(["resend"] * 10))
    r = runner.invoke(app, ["topup", str(d)])
    assert r.exit_code == 0
    assert "0 of 1 cells unclear" in r.output
    assert "defaultpick run" not in r.output
    r = runner.invoke(app, ["topup", str(tmp_path / "nope")])
    assert r.exit_code == 1
    assert "Traceback" not in r.output
