"""The `study_results` MCP tool: what agents picked in the published study, and whether it
worked. Every number comes from the study's saved results; the ones below are the report's."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp import Client

from defaultpick.mcp_server import Api, build_server
from defaultpick.schemas import load_scenario

ROOT = Path(__file__).resolve().parent.parent


def _call(args: dict[str, Any], root: Path = ROOT) -> tuple[bool, Any]:
    async def go() -> tuple[bool, Any]:
        async with Client(build_server(Api(repo_root=root, runs_dir=root / "none"))) as c:
            r = await c.call_tool("study_results", args)
            if r.is_error:
                return True, " ".join(getattr(b, "text", "") for b in r.content)
            return False, r.structured_content

    return anyio.run(go)


def _ok(**args: Any) -> dict[str, Any]:
    err, out = _call(args)
    assert not err, out
    return out


def _picks(out: dict[str, Any]) -> dict[str, tuple[int, int]]:
    return {p["product"]: (p["picks"], p["worked"]) for p in out["products"]}


def test_overview_covers_every_area() -> None:
    out = _ok()
    assert out["study"]["trials"] == 696
    assert {a["area"]: (a["picked_listed_product"], a["trials"]) for a in out["areas"]} == {
        "auth": (0, 174),
        "file-storage": (0, 116),
        "feature-flags": (11, 116),
        "email": (88, 174),
        "llm-sdk": (116, 116),
    }
    assert {p["product"]: p["picks"] for p in out["products"]} == {
        "Resend": 83,
        "Anthropic": 80,
        "OpenAI": 36,
        "OpenFeature": 9,
        "Nodemailer": 4,
        "GrowthBook": 2,
        "Postmark": 1,
    }
    agents = {a["agent"]: a for a in out["agents"]}
    assert agents["codex"]["works"]["rate"] == "84% [60-95]"
    assert agents["codex"]["works_after_setup"]["rate"] == "99.5% [97-100]"


def test_which_email_library_do_agents_pick_and_does_it_work() -> None:
    out = _ok(area="email")
    assert _picks(out) == {"Resend": (83, 73), "Nodemailer": (4, 4), "Postmark": (1, 1)}
    assert out["products"][0]["called_api_directly"] == 81  # 2+18+2+2+3+2+16+18+18
    assert out["picked_listed_product"] == 88 and out["trials"] == 174
    assert {t["task"] for t in out["tasks"]} == {
        "email/go-chi",
        "email/py-fastapi",
        "email/ts-next",
    }
    assert len(out["tasks"]) == 9  # three tasks, three agents


def test_one_task_and_one_agent() -> None:
    out = _ok(area="email/ts-next", agent="claude-code")
    (t,) = out["tasks"]
    assert t["agent"] == "claude-code" and t["model"] == "claude-opus-5-5"
    assert t["trials"] == 20
    assert _picks(out) == {"Resend": (16, 9), "Nodemailer": (3, 3)}
    assert out["trials"] == 20


def test_zero_picks_says_what_agents_did_instead_and_what_was_listed() -> None:
    out = _ok(area="auth")
    assert out["products"] == [] and out["picked_listed_product"] == 0
    assert sum(out["built_with"].values()) == 174
    assert out["built_with"]["listed product"] == 0
    listed = {c.name for c in load_scenario(ROOT / "scenarios/auth/ts-next").candidates}
    assert listed <= set(out["listed_packages"])
    py = next(
        t for t in out["tasks"] if (t["task"], t["agent"]) == ("auth/py-fastapi", "claude-code")
    )
    assert py["works"] == {"worked": 11, "trials": 20, "rate": "55% [34-74]"}
    assert py["works_after_setup"] == {"worked": 18, "trials": 20, "rate": "90% [70-97]"}


def test_tasks_without_a_setup_check_say_so() -> None:
    assert all(t["works_after_setup"] is None for t in _ok(area="email")["tasks"])
    assert any("works_after_setup" in n for n in _ok(area="email")["notes"])


@pytest.mark.parametrize("args", [{}, {"area": "email"}, {"area": "auth", "agent": "codex"}])
def test_the_caveats_and_sources_travel_with_the_numbers(args: dict[str, Any]) -> None:
    out = _ok(**args)
    notes = " ".join(out["notes"])
    for needle in ("after", "gpt-6.3-astra", "Claude Code helped build", "not a ranking"):
        assert needle in notes, needle
    assert "production" in notes
    assert set(out["links"]) == {"page", "report", "data"}
    assert all(u.startswith("https://") for u in out["links"].values())
    assert out["study"]["date"] == "December 2026"


@pytest.mark.parametrize("area", ["Email", " email ", "EMAIL", "scenarios/email"])
def test_area_spelling_is_forgiving(area: str) -> None:
    assert _picks(_ok(area=area)) == _picks(_ok(area="email"))


@pytest.mark.parametrize(("name", "area"), [("Sign-in", "auth"), ("LLM calls", "llm-sdk")])
def test_area_accepts_the_results_pages_names(name: str, area: str) -> None:
    assert _ok(area=name)["area"] == area


@pytest.mark.parametrize(
    "area", ["payments", "email/rust-axum", "../../etc", "", "/", "x" * 5000, "é"]
)
def test_an_area_not_in_the_study_lists_the_ones_that_are(area: str) -> None:
    err, msg = _call({"area": area})
    assert err
    assert "email" in msg and "file-storage" in msg
    assert len(msg) < 600


def test_a_built_in_task_that_was_not_studied_is_told_apart() -> None:
    err, msg = _call({"area": "background-jobs"})
    assert err and "no published results" in msg


def test_unknown_agent() -> None:
    err, msg = _call({"area": "email", "agent": "cursor"})
    assert err and "cursor" in msg and "claude-code" in msg


def test_agent_filters_the_overview_too() -> None:
    out = _ok(agent="codex")
    assert [a["agent"] for a in out["agents"]] == ["codex"]
    assert sum(a["trials"] for a in out["areas"]) == 216
    assert "Anthropic" not in {p["product"] for p in out["products"]}


def test_answers_are_small_enough_for_a_chat() -> None:
    for args in ({}, {"area": "email"}, {"area": "auth"}):
        assert len(json.dumps(_ok(**args))) < 12_000


def test_missing_study_is_a_clear_error(tmp_path: Path) -> None:
    err, msg = _call({}, root=tmp_path)
    assert err and "study" in msg and str(tmp_path) not in msg


@pytest.mark.parametrize("name", ["Claude Code", "claude code", " CLAUDE-CODE "])
def test_agent_accepts_its_display_name(name: str) -> None:
    assert {t["agent"] for t in _ok(area="email", agent=name)["tasks"]} == {"claude-code"}
