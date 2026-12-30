"""MCP server (M8): DefaultPick for AI clients, over stdio.

Five tools: plan_run, estimate_cost, run and get_report, as the spec names them, and
study_results, which answers from the published study (decision 0024). All are read-only and
spend nothing. `run` is always a dry run (decided with OG on 2026-12-25):
it returns the plan, the cost estimate and the exact CLI command, and never starts agents.
Live runs stay on the CLI, where a person types --budget-usd and the keys are in their own
environment, so no API key ever reaches this server.

Arguments from the client are untrusted: scenarios resolve only inside scenarios/, and run
ids only inside the runs folder or traces/golden/.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations

from defaultpick.paths import from_source
from defaultpick.plan import estimate_cost, expand, load_history
from defaultpick.published import study_results
from defaultpick.report.model import build_report
from defaultpick.report.render import to_json, to_markdown
from defaultpick.run.runner import AGENTS
from defaultpick.scenarios.directed import resolve_target
from defaultpick.schemas import Scenario, TrialResult, load_scenario

MAX_TRIALS = 10_000
"""Per scenario x agent cell; the CLI has no cap, but a client typo shouldn't plan a million."""
MAX_LISTED = 500
"""plan_run lists at most this many trials (the count is always exact)."""
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)
INSTRUCTIONS = (
    "DefaultPick measures whether coding agents pick, install and correctly use libraries. "
    "To answer which library or service agents pick for something (email, sign-in, file "
    "storage, feature flags, LLM calls) and whether it works, use study_results. "
    "Scenarios are '<category>/<stack>' ids such as 'email/ts-next'. These tools only plan, "
    "estimate and report; they never start agents or spend money. For a live run, show the "
    "user the `live_command` from the run tool; they run it themselves with a --budget-usd."
)


@dataclass
class Api:
    """The tools' logic, separate from MCP so it can be tested and reused directly."""

    repo_root: Path
    runs_dir: Path

    # --- argument checks ---------------------------------------------------------------

    def scenario_dir(self, ref: str) -> Path:
        """'email/ts-next' or 'scenarios/email/ts-next' -> its folder; nothing else."""
        hint = "use <category>/<stack>, e.g. email/ts-next"
        rel = ref.strip().removeprefix("scenarios/").strip("/")
        parts = rel.split("/")
        if len(parts) != 2 or not all(_NAME.match(p) for p in parts):
            raise ValueError(f"no scenario {ref!r}: {hint}")
        library = (self.repo_root / "scenarios").resolve()
        d = (library / rel).resolve()
        if library not in d.parents or not (d / "scenario.yaml").is_file():
            raise ValueError(f"no scenario {ref!r}: {hint}")
        return d

    def _scenarios(self, refs: list[str]) -> list[Scenario]:
        if not refs:
            raise ValueError("give at least one scenario, e.g. email/ts-next")
        return [load_scenario(self.scenario_dir(r)) for r in refs]

    @staticmethod
    def _agents(agents: list[str]) -> list[str]:
        if not agents:
            raise ValueError(f"give at least one agent: {sorted(AGENTS)}")
        unknown = [a for a in agents if a not in AGENTS]
        if unknown:
            raise ValueError(f"unknown agent(s) {unknown}; known: {sorted(AGENTS)}")
        return list(dict.fromkeys(agents))

    @staticmethod
    def _trials(trials: int) -> int:
        if not 1 <= trials <= MAX_TRIALS:
            raise ValueError(f"trials must be between 1 and {MAX_TRIALS}, got {trials}")
        return trials

    @staticmethod
    def _target(scenarios: list[Scenario], package: str | None) -> str | None:
        if package is None:
            return None
        names = {resolve_target(s, package).name for s in scenarios}
        if len(names) != 1:
            raise ValueError(f"{package!r} names different candidates: {sorted(names)}")
        return names.pop()

    # --- tools -----------------------------------------------------------------------

    def plan_run(
        self,
        scenarios: list[str],
        agents: list[str],
        trials: int,
        seed: int = 0,
        package: str | None = None,
    ) -> dict[str, Any]:
        loaded = self._scenarios(scenarios)
        agent_list = self._agents(agents)
        target = self._target(loaded, package)
        planned = expand(loaded, agent_list, self._trials(trials), seed, target=target)
        by_id = {s.id: s for s in loaded}
        worst = sum(by_id[t.scenario_id].budget.max_usd for t in planned if AGENTS[t.agent].live)
        listed = [
            {
                "trial_id": t.trial_id,
                "scenario_id": t.scenario_id,
                "agent": t.agent,
                "prompt_id": t.prompt_id,
                "persona": t.persona,
            }
            for t in planned[:MAX_LISTED]
        ]
        return {
            "n_trials": len(planned),
            "trials": listed,
            "truncated": len(planned) > MAX_LISTED,
            "worst_case_usd": round(worst, 2),
            "worst_case_basis": "each live trial at its scenario's max_usd",
            "target": target,
            "seed": seed,
        }

    def estimate_cost(
        self,
        scenarios: list[str],
        agents: list[str],
        trials: int,
        budget_usd: float | None = None,
        model: str | None = None,
        package: str | None = None,
    ) -> dict[str, Any]:
        loaded = self._scenarios(scenarios)
        agent_list = self._agents(agents)
        target = self._target(loaded, package)
        if budget_usd is not None and budget_usd <= 0:
            raise ValueError(f"budget_usd must be more than 0, got {budget_usd}")
        planned = expand(loaded, agent_list, self._trials(trials), 0, target=target)
        models = {a: (model or AGENTS[a].model) if AGENTS[a].live else None for a in agent_list}
        history = load_history([self.runs_dir, self.repo_root / "traces" / "golden"])
        cells = estimate_cost(planned, {s.id: s for s in loaded}, history, models)
        total = sum(c.total for c in cells)
        return {
            "spent_usd": 0,
            "cells": [
                {
                    "scenario_id": c.scenario_id,
                    "agent": c.agent,
                    "model": c.model,
                    "trials": c.trials,
                    "per_trial_usd": round(c.per_trial, 4),
                    "total_usd": round(c.total, 2),
                    "source": c.source,
                    "n_measured": c.n_measured,
                }
                for c in cells
            ],
            "total_usd": round(total, 2),
            "budget_usd": budget_usd,
            "within_budget": None if budget_usd is None else total <= budget_usd,
            "target": target,
            "note": "Expected cost from recorded LiteLLM spend of earlier runs (mean per "
            "trial, same agent and model); a scenario with no record uses its max_usd as an "
            "upper bound. Nothing was run.",
        }

    def run(
        self,
        scenarios: list[str],
        agents: list[str],
        trials: int,
        budget_usd: float | None = None,
        seed: int | None = None,
        package: str | None = None,
    ) -> dict[str, Any]:
        est = self.estimate_cost(scenarios, agents, trials, budget_usd, None, package)
        dirs = [self.scenario_dir(s).relative_to(self.repo_root.resolve()) for s in scenarios]
        prefix = "uv run " if from_source() else ""
        cmd = [f"{prefix}defaultpick run", *(d.as_posix() for d in dirs)]
        cmd += ["--agents", ",".join(self._agents(agents)), "--trials", str(trials)]
        cmd += ["--budget-usd", "<USD>" if budget_usd is None else format(budget_usd, "g")]
        if est["target"] is not None:
            cmd += ["--package", est["target"]]
        if seed is not None:
            cmd += ["--seed", str(seed)]
        return {
            "dry_run": True,
            "spent_usd": 0,
            "estimate": est,
            "live_command": " ".join(cmd),
            "note": "This server never starts live runs. To run for real, the user runs "
            "live_command with Docker running and vendor keys in their own "
            "environment; --budget-usd is a hard cap enforced by the proxy.",
        }

    def run_dir(self, run_id: str) -> Path:
        """A run name under the runs folder, or golden/<milestone>/<name>."""
        rid = run_id.strip()
        if rid.startswith("golden/"):
            parts = rid.removeprefix("golden/").split("/")
            root = (self.repo_root / "traces" / "golden").resolve()
        else:
            parts = [rid]
            root = self.runs_dir.resolve()
        if not parts or not all(_NAME.match(p) and ".." not in p for p in parts):
            raise ValueError(
                f"{run_id!r} is not a run id: give a run name from the runs folder or "
                "golden/<milestone>/<name>"
            )
        d = root.joinpath(*parts)
        if not (d / "results.jsonl").is_file():
            known = ", ".join(self.known_runs()) or "none"
            raise ValueError(f"no run {run_id!r}. Known runs: {known}")
        return d

    def known_runs(self) -> list[str]:
        out: list[str] = []
        if self.runs_dir.is_dir():
            out += sorted(p.parent.name for p in self.runs_dir.glob("*/results.jsonl"))[-20:]
        golden = self.repo_root / "traces" / "golden"
        out += sorted(
            "golden/" + p.parent.relative_to(golden).as_posix()
            for p in golden.glob("*/*/results.jsonl")
        )
        return out

    def get_report(self, run_id: str, format: str = "markdown") -> dict[str, Any]:
        if format not in ("markdown", "json"):
            raise ValueError(f"format must be markdown or json, got {format!r}")
        d = self.run_dir(run_id)
        rows = [
            TrialResult.model_validate_json(x)
            for x in (d / "results.jsonl").read_text().splitlines()
            if x.strip()
        ]
        ids = sorted({r.scenario_id for r in rows})
        scen = {i: load_scenario(self.repo_root / "scenarios" / i) for i in ids}
        rep = build_report(rows, scen)
        text = to_markdown(rep) if format == "markdown" else to_json(rep)
        return {"run_id": run_id, "format": format, "report": text}

    def study_results(self, area: str | None = None, agent: str | None = None) -> dict[str, Any]:
        return study_results(self.repo_root, area, agent)


def _default_agents(agents: list[str] | None) -> list[str]:
    """Omitted means claude-code; an explicit empty list is an error (Api._agents)."""
    return ["claude-code"] if agents is None else agents


def _told(fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Bad arguments are the client's to fix: pass the reason on as a ToolError (the SDK
    hides the text of any other exception and reports a crash)."""
    try:
        return fn()
    except ValueError as e:
        raise ToolError(str(e)) from e


def build_server(api: Api) -> MCPServer:
    server: MCPServer = MCPServer("defaultpick", instructions=INSTRUCTIONS)

    @server.tool(annotations=READ_ONLY)
    def plan_run(
        scenarios: list[str],
        agents: list[str] | None = None,
        trials: int = 30,
        seed: int = 0,
        package: str | None = None,
    ) -> dict[str, Any]:
        """Plan a DefaultPick run without running it: the trials (scenario, agent, prompt,
        persona) and a worst-case cost bound. scenarios: ids like 'email/ts-next'. agents:
        default ['claude-code']. trials: per scenario and agent. package: directed mode, every
        prompt names this candidate."""
        return _told(
            lambda: api.plan_run(scenarios, _default_agents(agents), trials, seed, package)
        )

    @server.tool(annotations=READ_ONLY)
    def estimate_cost(
        scenarios: list[str],
        agents: list[str] | None = None,
        trials: int = 30,
        budget_usd: float | None = None,
        model: str | None = None,
        package: str | None = None,
    ) -> dict[str, Any]:
        """Dry-run cost estimate for a DefaultPick run, from recorded spend of earlier runs;
        nothing is run or spent. Returns per-cell and total USD, and whether it fits
        budget_usd if given. scenarios: ids like 'email/ts-next'. agents: default
        ['claude-code']."""
        return _told(
            lambda: api.estimate_cost(
                scenarios, _default_agents(agents), trials, budget_usd, model, package
            )
        )

    @server.tool(annotations=READ_ONLY)
    def run(
        scenarios: list[str],
        agents: list[str] | None = None,
        trials: int = 30,
        budget_usd: float | None = None,
        seed: int | None = None,
        package: str | None = None,
    ) -> dict[str, Any]:
        """Prepare a DefaultPick run as a dry run: plan and cost estimate plus the exact CLI
        command for a live run. This server never starts agents or spends money; the user
        runs live_command themselves with a --budget-usd cap."""
        return _told(
            lambda: api.run(scenarios, _default_agents(agents), trials, budget_usd, seed, package)
        )

    @server.tool(annotations=READ_ONLY)
    def get_report(run_id: str, format: str = "markdown") -> dict[str, Any]:
        """Report of a finished run: pick, install and correct-use rates with 95% intervals
        per scenario and agent. run_id: a run name from the runs folder or
        'golden/<milestone>/<name>' for recorded runs. format: 'markdown' or 'json'."""
        return _told(lambda: api.get_report(run_id, format))

    @server.tool(annotations=READ_ONLY)
    def study_results(area: str | None = None, agent: str | None = None) -> dict[str, Any]:
        """Which libraries and services coding agents picked when nobody named one, and whether
        the code worked, from DefaultPick's published study (696 trials, December 2026). Free
        and instant. area: 'auth', 'file-storage', 'feature-flags', 'email' or 'llm-sdk', or one
        task like 'email/ts-next'; omit it for an overview. agent: 'claude-code', 'codex' or
        'opencode'; omit it for all three. Pass on the notes that affect your answer."""
        return _told(lambda: api.study_results(area, agent))

    return server


__all__ = ["Api", "build_server"]
