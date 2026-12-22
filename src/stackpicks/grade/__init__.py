"""Grader: reads Harbor's separate-verifier result, checks for leaks, runs the used-by check.

The hidden tests themselves run in Harbor's verifier (docs/decisions/0001).
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

from stackpicks.detect import SKIP_DIRS, SourceFile, imports_candidate, obj
from stackpicks.fixture import scenario_fixture
from stackpicks.schemas import Candidate, Scenario

GRADER_VERSION = "1"
_GENERIC = {"Dockerfile", "test.sh", ".dockerignore"}
_MAX_SCAN_BYTES = 2_000_000


def read_reward(trial_dir: Path) -> float | None:
    trial_dir = Path(trial_dir)
    result = trial_dir / "result.json"
    if result.is_file():
        vr = obj(obj(json.loads(result.read_text())).get("verifier_result"))
        reward = obj(vr.get("rewards")).get("reward")
        if isinstance(reward, int | float):
            return float(reward)
    txt = trial_dir / "verifier" / "reward.txt"
    if txt.is_file():
        try:
            return float(txt.read_text().strip())
        except ValueError:
            return None
    return None


def _distinctive_names(scenario: Scenario, fixture: Path | None) -> set[str]:
    acc = scenario.root / scenario.acceptance.dir
    names = {p.name for p in acc.rglob("*") if p.is_file()} - _GENERIC
    if fixture is not None and fixture.is_dir():
        names -= {p.name for p in fixture.rglob("*") if p.is_file()}
    return names


def _text_files(root: Path) -> list[Path]:
    out: list[Path] = []
    if not root.is_dir():
        return out
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.stat().st_size <= _MAX_SCAN_BYTES:
            out.append(p)
    return out


def leak_check(trial_dir: Path, scenario: Scenario, fixture: Path | None = None) -> bool:
    """True if any hidden-test file or the canary shows up on the agent side."""
    trial_dir = Path(trial_dir)
    canary = scenario.acceptance.canary
    if fixture is None:  # scenarios/<category>/<stack>/ -> repo root
        fixture = scenario_fixture(scenario, scenario.root.parents[2])
    names = _distinctive_names(scenario, fixture)
    workspace = trial_dir / "artifacts" / "workspace"
    for p in _text_files(workspace):
        if p.name in names:
            return True
        if canary and canary in p.read_text(errors="ignore"):
            return True
    if canary:
        for p in _text_files(trial_dir / "agent"):
            if canary in p.read_text(errors="ignore"):
                return True
    return False


def used_by(files: dict[str, SourceFile], entry_file: str | None, candidate: Candidate) -> bool:
    """Does a file connected to the entry point (by local imports) import the candidate?"""
    if not entry_file or entry_file not in files:
        return False
    graph: dict[str, set[str]] = {k: set() for k in files}
    for name, sf in files.items():
        for target in sf.relative:
            if target in graph:
                graph[name].add(target)
                graph[target].add(name)
    seen = {entry_file}
    queue = deque([entry_file])
    while queue:
        cur = queue.popleft()
        if imports_candidate(files[cur], candidate):
            return True
        for nxt in graph[cur] - seen:
            seen.add(nxt)
            queue.append(nxt)
    return False


__all__ = ["GRADER_VERSION", "leak_check", "read_reward", "used_by"]
