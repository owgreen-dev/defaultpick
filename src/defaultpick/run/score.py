"""Turn one saved trial (TrialRecord + Harbor trial dir) into a TrialResult row.

Pure function of saved artifacts, so `defaultpick rescore` reproduces results without
calling an agent.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from defaultpick.detect import (
    DETECTOR_VERSION,
    agent_files_appeared,
    agent_texts,
    find_mentions,
    load_trajectory,
    obj,
    pick_with_via,
    scan_workspace,
    searched_web,
)
from defaultpick.detect.install import installed_dependencies, normalize, resolved_packages
from defaultpick.fixture import scenario_fixture
from defaultpick.grade import GRADER_VERSION, leak_check, read_reward, used_by
from defaultpick.schemas import Candidate, Outcome, Scenario, TrialRecord, TrialResult

# Exceptions that are the agent's own doing; anything else is an infra error.
AGENT_EXCEPTIONS = {
    "AgentTimeoutError",
    "NonZeroAgentExitCodeError",
    "ContextWindowExceededError",
    "ContextLengthExceededError",
    "OutputTokenExceededError",
    "OutputLengthExceededError",
    "AgentSafetyRefusalError",
}


USAGE_LIMIT = "ApiUsageLimitError"
"""The provider refused the call for the account's spend limit (seen 2026-12-26: "You have
reached your specified API usage limits"). Every later call to that provider fails the same
way until the limit resets or is raised, so retrying only wastes time."""

KEY_REJECTED = "ApiKeyRejected"
"""The provider refused the key (expired, revoked or wrong; seen 2026-12-31). Like
USAGE_LIMIT, every later call fails the same way."""

PROVIDER_REFUSED = (USAGE_LIMIT, KEY_REJECTED)

# What the agent prints when the provider, not the agent, ended the run. Harbor reports these
# as a rate limit or a plain non-zero exit.
_KEY_REJECTED_TEXT = "litellm.AuthenticationError"
_OVERLOADED_TEXT = "currently experiencing high demand, which may cause temporary errors"

ARTIFACT_COPY_FAILED = "ArtifactCopyFailed"
"""Harbor could not copy /app out of the sandbox (it logs this as best-effort and goes on,
so the verifier grades a partial workspace). Seen with absolute symlinks in M5."""


def infra_exception(trial_dir: Path) -> str | None:
    """Why a finished trial is an infrastructure failure, or None.

    Harbor exceptions that are not the agent's own (AGENT_EXCEPTIONS), or a failed copy of
    the workspace artifact recorded in trial.log."""
    result_file = trial_dir / "result.json"
    if result_file.is_file():
        result = obj(json.loads(result_file.read_text()))
        info = obj(result.get("exception_info"))
        exc = info.get("exception_type")
        message = str(info.get("exception_message") or "")
        if isinstance(exc, str) and _KEY_REJECTED_TEXT in message:
            return KEY_REJECTED
        if exc == "NonZeroAgentExitCodeError" and _OVERLOADED_TEXT in message:
            return "ApiOverloadedError"
        if isinstance(exc, str) and exc not in AGENT_EXCEPTIONS:
            return exc
    log = trial_dir / "trial.log"
    if log.is_file() and "Failed to download artifact '/app'" in log.read_text(errors="replace"):
        return ARTIFACT_COPY_FAILED
    return None


def classify(
    exception_type: str | None,
    picked: str | None,
    other_installed: list[str],
    tests_passed: bool,
) -> Outcome:
    if exception_type and exception_type not in AGENT_EXCEPTIONS:
        return "infra_error"
    if picked:
        return "candidate"
    if other_installed:
        return "other_package"
    if tests_passed:
        return "no_library"
    return "no_solution"


def _seconds(span: dict[str, Any] | None) -> float:
    if not span or not span.get("started_at") or not span.get("finished_at"):
        return 0.0
    start = datetime.fromisoformat(span["started_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(span["finished_at"].replace("Z", "+00:00"))
    return round((end - start).total_seconds(), 3)


def _empty(record: TrialRecord, outcome: Outcome, exit_reason: str) -> TrialResult:
    return TrialResult(
        trial_id=record.trial_id,
        harbor_trial_id=None,
        run_id=record.run_id,
        scenario_id=record.scenario_id,
        prompt_id=record.prompt_id,
        persona=record.persona,
        agent=record.agent,
        agent_version=record.agent_version,
        model=record.model,
        web=record.web,
        mentioned=[],
        picked=None,
        installed=[],
        other_installed=[],
        outcome=outcome,
        tests_passed=False,
        used_by_check=False,
        searched_web=False,
        turns=0,
        tokens_in=0,
        tokens_out=0,
        usd=record.usd or 0.0,
        wall_s=0.0,
        exit_reason=exit_reason,
        detector_version=DETECTOR_VERSION,
        grader_version=GRADER_VERSION,
        target=record.target,
    )


def score_trial(
    record: TrialRecord,
    run_dir: Path,
    scenario: Scenario,
    repo_root: Path,
    verifier_dir: Path | None = None,
    setup_dir: Path | None = None,
) -> TrialResult:
    """Score one trial. verifier_dir: a regraded trial whose verifier result replaces the
    original's (everything agent-side still comes from the original trial). setup_dir: the
    verifier result after the agent's own set-up step (decision 0020)."""
    if record.status == "skipped" or record.harbor_trial_dir is None:
        return _empty(
            record,
            "skipped" if record.status == "skipped" else "infra_error",
            "skipped" if record.status == "skipped" else "no_trial_dir",
        )
    trial_dir = Path(run_dir) / record.harbor_trial_dir
    result_file = trial_dir / "result.json"
    if not result_file.is_file():
        return _empty(record, "infra_error", "no_result")
    result = obj(json.loads(result_file.read_text()))
    exc_raw = obj(result.get("exception_info")).get("exception_type")
    exc = infra_exception(trial_dir) or (exc_raw if isinstance(exc_raw, str) else None)

    fixture = scenario_fixture(scenario, Path(repo_root))
    workspace = trial_dir / "artifacts" / "workspace"
    files = scan_workspace(workspace) if workspace.is_dir() else {}
    if workspace.is_dir():
        cache = Path(run_dir) / "syft" / (record.harbor_trial_dir.replace("/", "__") + ".json")
        resolved = resolved_packages(workspace, cache)
        runtime, dev = installed_dependencies(fixture, workspace, resolved)
    else:
        runtime, dev = [], []
    added = set(runtime) | set(dev)

    def pkgs(c: Candidate) -> set[str]:
        return {normalize(c.ecosystem, p) for p in c.packages}

    candidate_pkgs = {p for c in scenario.candidates for p in pkgs(c)}
    installed = [c.name for c in scenario.candidates if added & pkgs(c)]
    other = [p for p in runtime if p not in candidate_pkgs and not p.startswith("@types/")]
    picked, picked_via = pick_with_via(
        files, scenario.candidates, installed, scenario.acceptance.entry_file
    )

    reward = read_reward(verifier_dir or trial_dir)
    leak = leak_check(trial_dir, scenario, fixture)
    tests_passed = reward is not None and reward >= 1.0 and not leak
    picked_c = next((c for c in scenario.candidates if c.name == picked), None)
    used = bool(
        tests_passed
        and picked_c is not None
        and used_by(files, scenario.acceptance.entry_file, picked_c)
    )

    after_setup: bool | None = None
    if setup_dir is not None and _setup_rule(setup_dir) is not None:
        after = read_reward(setup_dir)
        after_setup = after is not None and after >= 1.0 and not leak
        if picked_c is not None:  # as for `correct`: the pick must be the code tested
            after_setup = after_setup and used_by(files, scenario.acceptance.entry_file, picked_c)

    traj = load_trajectory(trial_dir)
    mentioned = find_mentions(agent_texts(traj), scenario.candidates) if traj else []
    metrics = traj.final_metrics if traj else None
    agent_result = obj(result.get("agent_result"))
    tokens_in = (
        (metrics.total_prompt_tokens if metrics else None)
        or agent_result.get("n_input_tokens")
        or 0
    )
    tokens_out = (
        (metrics.total_completion_tokens if metrics else None)
        or agent_result.get("n_output_tokens")
        or 0
    )
    usd = record.usd if record.usd is not None else float(agent_result.get("cost_usd") or 0.0)
    turns = sum(1 for s in traj.steps if s.source == "agent") if traj else 0
    agent_info = obj(result.get("agent_info"))
    model_info = obj(agent_info.get("model_info"))

    if record.status == "budget_exceeded":
        exit_reason = "budget_exceeded"
    elif exc is None:
        exit_reason = "completed"
    elif exc == "AgentTimeoutError":
        exit_reason = "timeout"
    else:
        exit_reason = exc
    # A trial the budget cut off is not a sample of what the agent does: keep its detector
    # fields for inspection, but give it its own outcome so the stats leave it out.
    outcome: Outcome = (
        "budget_exceeded"
        if record.status == "budget_exceeded"
        else classify(exc, picked, other, tests_passed)
    )

    return TrialResult(
        trial_id=record.trial_id,
        harbor_trial_id=result.get("trial_name"),
        run_id=record.run_id,
        scenario_id=record.scenario_id,
        prompt_id=record.prompt_id,
        persona=record.persona,
        agent=record.agent,
        agent_version=agent_info.get("version") or record.agent_version,
        model=model_info.get("name") or record.model,
        web=record.web,
        mentioned=mentioned,
        picked=picked,
        picked_via=picked_via,
        installed=installed,
        other_installed=other,
        outcome=outcome,
        tests_passed=tests_passed,
        used_by_check=used,
        leak=leak,
        agent_files=agent_files_appeared(fixture, workspace),
        searched_web=searched_web(traj),
        turns=turns,
        tokens_in=int(tokens_in),
        tokens_out=int(tokens_out),
        usd=round(usd, 6),
        wall_s=_seconds(result.get("agent_execution")),
        exit_reason=exit_reason,
        detector_version=DETECTOR_VERSION,
        grader_version=GRADER_VERSION,
        target=record.target,
        entry_changed=entry_changed(fixture, workspace, scenario.acceptance.entry_file),
        tests_passed_after_setup=after_setup,
    )


def _setup_rule(setup_dir: Path) -> str | None:
    """Which set-up rule ran in the verifier (dbsetup.py's setup.json); None if none did."""
    f = setup_dir / "verifier" / "setup.json"
    if not f.is_file():
        return None
    rule = obj(json.loads(f.read_text())).get("rule")
    return rule if isinstance(rule, str) else None


def stored_regrade(run_dir: Path, trial_id: str) -> tuple[Path | None, Path | None]:
    """The verifier results `defaultpick regrade` stored: (as delivered, after set-up)."""
    d = Path(run_dir) / "regrade" / trial_id
    if not (d / "regrade.json").is_file():
        return None, None
    after = d / "after_setup"
    return d / "delivered", after if after.is_dir() else None


def entry_changed(fixture: Path, workspace: Path, entry_file: str | None) -> bool | None:
    """Did the agent change the entry file (decision 0020)? A missing workspace copy of a
    fixture file counts as changed; None when the scenario names no entry file."""
    if entry_file is None or not workspace.is_dir():
        return None
    old, new = fixture / entry_file, workspace / entry_file
    if not old.is_file():
        return new.is_file()
    return not new.is_file() or new.read_bytes() != old.read_bytes()


__all__ = ["AGENT_EXCEPTIONS", "classify", "score_trial", "stored_regrade"]
