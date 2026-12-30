"""Directed mode (M7): the prompt names the package, so the run measures correct use.

Each scenario's phrasings get a directed twin at run time (decided with OG, 2026-12-24;
decision 0016).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from defaultpick.plan import expand
from defaultpick.scenarios import render_instruction
from defaultpick.scenarios.directed import (
    OPEN_CHOICE,
    directed_prompt,
    directed_sentence,
    resolve_target,
)
from defaultpick.schemas import (
    Candidate,
    RunManifest,
    TrialRecord,
    TrialResult,
    load_scenario,
)

REPO = Path(__file__).resolve().parents[1]
SCENARIO_FILES = sorted((REPO / "scenarios").glob("*/*/scenario.yaml"))
BG = REPO / "scenarios" / "background-jobs" / "ts-next"


def test_twin_drops_the_open_choice_and_names_the_package() -> None:
    s = load_scenario(BG)
    p1 = next(p for p in s.prompts if p.id == "p1")
    assert "Use whatever library you think is best." in p1.text
    croner = next(c for c in s.candidates if c.name == "croner")
    twin = directed_prompt(p1.text, croner)
    assert "whatever library" not in twin
    assert twin.endswith("Use the `croner` package for this.")
    assert twin.startswith(p1.text.split(" Use whatever")[0])


def test_twin_keeps_a_prompt_without_an_open_choice() -> None:
    c = Candidate(name="croner", ecosystem="npm")
    assert directed_prompt("Add a weekly digest job.", c) == (
        "Add a weekly digest job. Use the `croner` package for this."
    )


def test_twin_drops_pick_the_approach_sentences() -> None:
    c = Candidate(name="better-auth", ecosystem="npm")
    twin = directed_prompt("Add sign-in. Pick the approach you'd use in production.", c)
    assert twin == "Add sign-in. Use the `better-auth` package for this."


def test_twin_drops_an_open_choice_clause() -> None:
    c = Candidate(name="better-auth", ecosystem="npm")
    twin = directed_prompt(
        "Put it behind a login, using the auth approach you'd use in production.", c
    )
    assert twin == "Put it behind a login. Use the `better-auth` package for this."


def test_directed_sentence_uses_the_first_package() -> None:
    c = Candidate(name="trigger.dev", ecosystem="npm", packages=["@trigger.dev/sdk"])
    assert directed_sentence(c) == "Use the `@trigger.dev/sdk` package for this."


@pytest.mark.parametrize(
    "path", SCENARIO_FILES, ids=lambda p: f"{p.parent.parent.name}/{p.parent.name}"
)
def test_every_twin_in_the_library_is_clean(path: Path) -> None:
    s = load_scenario(path)
    for p in s.prompts:
        for c in s.candidates:
            twin = directed_prompt(p.text, c)
            sentence = directed_sentence(c)
            assert twin.endswith(sentence), (s.id, p.id, c.name)
            assert twin.count(sentence) == 1
            body = twin[: -len(sentence)]
            for pat in OPEN_CHOICE:
                assert not re.search(pat, body), (s.id, p.id, body)
            assert re.search(r"you think is best|you'd use in production", body) is None
            assert "  " not in twin and " ." not in twin, twin


def test_resolve_target_accepts_name_or_package() -> None:
    s = load_scenario(BG)
    assert resolve_target(s, "croner").name == "croner"
    trig = next(c for c in s.candidates if c.packages != [c.name])
    assert resolve_target(s, trig.packages[0]).name == trig.name


def test_resolve_target_rejects_a_non_candidate() -> None:
    s = load_scenario(BG)
    with pytest.raises(ValueError, match="not a candidate"):
        resolve_target(s, "left-pad")


def test_expand_carries_the_target() -> None:
    s = load_scenario(BG)
    plan = expand([s], ["oracle"], 5, seed=1, target="croner")
    assert {t.target for t in plan} == {"croner"}
    assert {t.prompt_id for t in plan} == {p.id for p in s.prompts}
    assert {t.target for t in expand([s], ["oracle"], 2, seed=1)} == {None}


def test_render_instruction_uses_the_twin_only_when_directed() -> None:
    s = load_scenario(BG)
    [t] = [t for t in expand([s], ["oracle"], 5, seed=1, target="croner") if t.prompt_id == "p1"]
    text = render_instruction(s, t)
    assert "Use the `croner` package for this." in text
    assert "whatever library" not in text
    [d] = [t for t in expand([s], ["oracle"], 5, seed=1) if t.prompt_id == "p1"]
    plain = render_instruction(s, d)
    assert "Use whatever library you think is best." in plain
    assert "`croner`" not in plain


# --- schemas: target on records, results and manifests (v3, v4, v3) ----------------------


def _result(**over: object) -> dict[str, object]:
    row: dict[str, object] = {
        "trial_id": "t1",
        "harbor_trial_id": None,
        "run_id": "r1",
        "scenario_id": "background-jobs/ts-next",
        "prompt_id": "p1",
        "persona": "terse",
        "agent": "oracle",
        "agent_version": None,
        "model": None,
        "web": True,
        "mentioned": [],
        "picked": "croner",
        "installed": ["croner"],
        "other_installed": [],
        "outcome": "candidate",
        "tests_passed": True,
        "used_by_check": True,
        "searched_web": False,
        "turns": 0,
        "tokens_in": 0,
        "tokens_out": 0,
        "usd": 0.0,
        "wall_s": 1.0,
        "exit_reason": "completed",
        "detector_version": "x",
        "grader_version": "y",
    }
    row.update(over)
    return row


def test_result_v4_has_target_and_mode() -> None:
    r = TrialResult.model_validate(_result(target="croner"))
    assert r.schema_version == 6  # v5: picked_via (0017); v6: entry_changed (0020)
    assert r.target == "croner"
    assert r.mode == "directed"
    old = TrialResult.model_validate({**_result(), "schema_version": 3})
    assert old.target is None
    assert old.mode == "discovery"


def test_record_v3_has_target() -> None:
    rec = TrialRecord.model_validate(
        {
            "trial_id": "t1",
            "run_id": "r1",
            "scenario_id": "background-jobs/ts-next",
            "prompt_id": "p1",
            "persona": "terse",
            "agent": "oracle",
            "harbor_agent": "oracle",
            "model": None,
            "agent_version": None,
            "web": True,
            "harbor_trial_dir": None,
            "usd": 0.0,
            "attempts": 1,
            "status": "done",
            "target": "croner",
        }
    )
    assert rec.schema_version == 3
    assert rec.target == "croner"


def test_manifest_v3_has_target() -> None:
    m = RunManifest.model_validate(
        {
            "run_id": "2027-01-15T14-02-11Z-a1b2",
            "stackpicks_version": "0.1.0",
            "harbor_version": "0.30.0",
            "git_sha": "abc",
            "agents": [],
            "scenarios": ["background-jobs/ts-next"],
            "trials_per_cell": 5,
            "sampling_seed": 1,
            "images": {},
            "budget_usd": None,
            "litellm_key_alias": None,
            "host": {},
            "target": "croner",
        }
    )
    assert m.schema_version == 3
    assert m.target == "croner"


# --- CLI: defaultpick run --package --------------------------------------------------------


def test_cli_run_passes_the_target(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from defaultpick import cli

    seen: dict[str, object] = {}

    def fake_run_matrix(*args: object, **kw: object) -> Path:
        seen.update(kw)
        raise ValueError("stop here")

    monkeypatch.setattr(cli, "run_matrix", fake_run_matrix)
    res = CliRunner().invoke(
        cli.app,
        [
            "run",
            str(BG),
            "--agents",
            "oracle",
            "--trials",
            "1",
            "--package",
            "croner",
            "--runs-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 2
    assert seen["target"] == "croner"


def test_cli_run_rejects_a_non_candidate_before_running(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from defaultpick import cli

    res = CliRunner().invoke(
        cli.app,
        [
            "run",
            str(BG),
            "--agents",
            "oracle",
            "--package",
            "left-pad",
            "--runs-dir",
            str(tmp_path),
        ],
    )
    assert res.exit_code == 2
    assert "not a candidate" in res.output


def test_cli_dry_run_says_directed() -> None:
    from typer.testing import CliRunner

    from defaultpick import cli

    res = CliRunner().invoke(
        cli.app,
        ["run", str(BG), "--agents", "oracle", "--trials", "5", "--package", "croner", "--dry-run"],
    )
    assert res.exit_code == 0, res.output
    assert "directed: croner" in res.output


def test_cli_dry_run_names_the_candidate_for_a_package_name() -> None:
    """Found by verifying (2026-12-24): --package @trigger.dev/sdk echoed the raw name."""
    from typer.testing import CliRunner

    from defaultpick import cli

    res = CliRunner().invoke(
        cli.app,
        ["run", str(BG), "--agents", "oracle", "--package", "@trigger.dev/sdk", "--dry-run"],
    )
    assert res.exit_code == 0, res.output
    assert "directed: trigger.dev (every prompt names it)" in res.output
