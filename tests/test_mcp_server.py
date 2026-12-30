"""MCP server (M8): plan_run, estimate_cost, run (dry runs only) and get_report.

Tests talk to the server in-process through the SDK's own client, so they cost $0 and need
no agent, Docker or network.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp import Client

from defaultpick.mcp_server import Api, build_server

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_RUN = "golden/m7/action-acceptance-1"


def _call(api: Api, tool: str, args: dict[str, Any]) -> tuple[bool, Any]:
    """(is_error, structured result or error text)."""

    async def go() -> tuple[bool, Any]:
        async with Client(build_server(api)) as c:
            r = await c.call_tool(tool, args)
            if r.is_error:
                return True, " ".join(getattr(b, "text", "") for b in r.content)
            return False, r.structured_content

    return anyio.run(go)


def _tools(api: Api) -> dict[str, Any]:
    async def go() -> dict[str, Any]:
        async with Client(build_server(api)) as c:
            return {t.name: t for t in (await c.list_tools()).tools}

    return anyio.run(go)


@pytest.fixture
def api(tmp_path: Path) -> Api:
    return Api(repo_root=ROOT, runs_dir=tmp_path / "runs")


def test_server_lists_the_spec_tools_and_study_results(api: Api) -> None:
    tools = _tools(api)
    assert set(tools) == {"plan_run", "estimate_cost", "run", "get_report", "study_results"}
    for t in tools.values():
        assert t.description and len(t.description) > 40
    assert "scenarios" in tools["estimate_cost"].input_schema["properties"]


def test_estimate_cost_uses_recorded_spend(api: Api) -> None:
    err, out = _call(api, "estimate_cost", {"scenarios": ["background-jobs/ts-next"], "trials": 5})
    assert not err, out
    assert out["spent_usd"] == 0
    (cell,) = out["cells"]
    assert cell["scenario_id"] == "background-jobs/ts-next"
    assert cell["agent"] == "claude-code"
    assert cell["trials"] == 5
    assert cell["source"].startswith("measured")
    assert cell["n_measured"] > 0
    assert out["total_usd"] == pytest.approx(cell["per_trial_usd"] * 5, abs=0.01)


def test_estimate_cost_compares_with_a_budget(api: Api) -> None:
    _, small = _call(
        api,
        "estimate_cost",
        {"scenarios": ["background-jobs/ts-next"], "trials": 5, "budget_usd": 0.01},
    )
    assert small["within_budget"] is False
    _, big = _call(
        api,
        "estimate_cost",
        {"scenarios": ["background-jobs/ts-next"], "trials": 5, "budget_usd": 1000},
    )
    assert big["within_budget"] is True


def test_scenarios_accept_ids_and_repo_paths(api: Api) -> None:
    a = _call(api, "estimate_cost", {"scenarios": ["email/ts-next"], "trials": 1})[1]
    b = _call(api, "estimate_cost", {"scenarios": ["scenarios/email/ts-next"], "trials": 1})[1]
    assert a["cells"] == b["cells"]


@pytest.mark.parametrize(
    "ref",
    ["../../etc", "/etc/passwd", "scenarios/../pyproject.toml", "email", "nope/nothing", ""],
)
def test_scenarios_outside_the_library_are_refused(api: Api, ref: str) -> None:
    err, msg = _call(api, "estimate_cost", {"scenarios": [ref], "trials": 1})
    assert err
    assert "scenario" in msg


def test_unknown_agent_and_bad_trials_are_refused(api: Api) -> None:
    err, msg = _call(
        api, "estimate_cost", {"scenarios": ["email/ts-next"], "agents": ["cursor"], "trials": 1}
    )
    assert err and "cursor" in msg
    for bad in (0, -3, 100_001):
        err, msg = _call(api, "estimate_cost", {"scenarios": ["email/ts-next"], "trials": bad})
        assert err, bad


def test_plan_run_lists_trials_and_a_worst_case_bound(api: Api) -> None:
    err, out = _call(
        api,
        "plan_run",
        {"scenarios": ["email/ts-next"], "agents": ["claude-code", "codex"], "trials": 5},
    )
    assert not err, out
    assert out["n_trials"] == 10
    assert len(out["trials"]) == 10
    assert {t["agent"] for t in out["trials"]} == {"claude-code", "codex"}
    first = out["trials"][0]
    assert set(first) >= {"trial_id", "scenario_id", "agent", "prompt_id", "persona"}
    assert out["worst_case_usd"] > 0


def test_plan_run_directed_names_the_target(api: Api) -> None:
    _, out = _call(
        api,
        "plan_run",
        {"scenarios": ["background-jobs/ts-next"], "trials": 2, "package": "croner"},
    )
    assert out["target"] == "croner"
    err, msg = _call(
        api,
        "plan_run",
        {"scenarios": ["background-jobs/ts-next"], "trials": 2, "package": "left-pad"},
    )
    assert err and "left-pad" in msg


def test_run_is_always_a_dry_run(api: Api, tmp_path: Path) -> None:
    err, out = _call(
        api,
        "run",
        {"scenarios": ["background-jobs/ts-next"], "trials": 5, "budget_usd": 3},
    )
    assert not err, out
    assert out["dry_run"] is True
    assert out["spent_usd"] == 0
    assert out["estimate"]["cells"][0]["trials"] == 5
    cmd = out["live_command"]
    assert cmd.startswith("uv run defaultpick run scenarios/background-jobs/ts-next")
    assert "--budget-usd 3" in cmd and "--trials 5" in cmd
    assert "never starts live runs" in out["note"]
    assert not (tmp_path / "runs").exists()  # nothing was run or written


def test_run_without_budget_still_gives_a_command_with_a_placeholder(api: Api) -> None:
    _, out = _call(api, "run", {"scenarios": ["email/ts-next"], "trials": 2})
    assert "--budget-usd <USD>" in out["live_command"]


def test_get_report_markdown_and_json(api: Api) -> None:
    err, out = _call(api, "get_report", {"run_id": GOLDEN_RUN})
    assert not err, out
    assert out["format"] == "markdown"
    assert "## background-jobs · ts-next" in out["report"]
    _, js = _call(api, "get_report", {"run_id": GOLDEN_RUN, "format": "json"})
    rep = json.loads(js["report"])
    assert rep["schema_version"] == 3


def test_get_report_reads_the_runs_dir(api: Api) -> None:
    src = ROOT / "traces" / GOLDEN_RUN
    api.runs_dir.mkdir(parents=True)
    shutil.copy(src / "results.jsonl", api.runs_dir / "r1.jsonl")
    (api.runs_dir / "my-run").mkdir()
    shutil.copy(src / "results.jsonl", api.runs_dir / "my-run" / "results.jsonl")
    err, out = _call(api, "get_report", {"run_id": "my-run"})
    assert not err, out


@pytest.mark.parametrize(
    "run_id", ["../traces/golden/m7/action-acceptance-1", "/etc", "golden/../../pyproject.toml"]
)
def test_get_report_refuses_paths_outside_runs(api: Api, run_id: str) -> None:
    err, msg = _call(api, "get_report", {"run_id": run_id})
    assert err and "run" in msg


def test_get_report_unknown_run_lists_known_ones(api: Api) -> None:
    err, msg = _call(api, "get_report", {"run_id": "no-such-run"})
    assert err
    assert "golden/m7/action-acceptance-1" in msg


def test_get_report_bad_format(api: Api) -> None:
    err, msg = _call(api, "get_report", {"run_id": GOLDEN_RUN, "format": "pdf"})
    assert err and "markdown" in msg


def test_stdio_server_from_the_cli(tmp_path: Path) -> None:
    """The real entry point: `defaultpick mcp` as a subprocess, spoken to over stdio."""
    import sys

    from mcp import StdioServerParameters

    exe = Path(sys.executable).parent / "defaultpick"
    params = StdioServerParameters(
        command=str(exe), args=["mcp", "--runs-dir", str(tmp_path / "runs")], cwd=str(tmp_path)
    )

    async def go() -> tuple[set[str], Any]:
        async with Client(params) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            r = await c.call_tool(
                "estimate_cost", {"scenarios": ["background-jobs/ts-next"], "trials": 5}
            )
            return names, r.structured_content

    names, est = anyio.run(go)
    assert names == {"plan_run", "estimate_cost", "run", "get_report", "study_results"}
    assert est["spent_usd"] == 0 and est["cells"][0]["trials"] == 5


@pytest.mark.parametrize("tool", ["plan_run", "estimate_cost", "run"])
def test_an_explicit_empty_agent_list_is_refused_not_defaulted(api: Api, tool: str) -> None:
    err, msg = _call(api, tool, {"scenarios": ["email/ts-next"], "agents": [], "trials": 1})
    assert err and "agent" in msg
