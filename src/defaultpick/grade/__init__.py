"""Grader: reads Harbor's separate-verifier result, checks for leaks, runs the used-by check.

The hidden tests themselves run in Harbor's verifier (docs/decisions/0001).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from defaultpick.detect import SKIP_DIRS, SourceFile, obj, reachable, uses_candidate
from defaultpick.fixture import scenario_fixture
from defaultpick.schemas import Candidate, Scenario

# 3: leak check matches content, not file names (study 001); 4: files of one Go package
# count as connected (study 002)
GRADER_VERSION = "4"
# 2: used-by also follows calls to the provider's API hosts (0017)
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


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _hidden_hashes(scenario: Scenario, fixture: Path | None) -> set[str]:
    """SHA-256 of each non-empty hidden-acceptance file whose content isn't also in the
    fixture. Matching content, not names: agents name their own tests like the hidden ones."""
    acc = scenario.root / scenario.acceptance.dir
    hashes = {
        _sha(p)
        for p in acc.rglob("*")
        if p.is_file() and p.name not in _GENERIC and p.stat().st_size
    }
    if fixture is not None and fixture.is_dir():
        hashes -= {_sha(p) for p in fixture.rglob("*") if p.is_file()}
    return hashes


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
    """True if a hidden-test file's content or the canary shows up on the agent side."""
    trial_dir = Path(trial_dir)
    canary = scenario.acceptance.canary
    if fixture is None:  # scenarios/<category>/<stack>/ -> repo root
        fixture = scenario_fixture(scenario, scenario.root.parents[2])
    hidden = _hidden_hashes(scenario, fixture)
    workspace = trial_dir / "artifacts" / "workspace"
    for p in _text_files(workspace):
        if _sha(p) in hidden:
            return True
        if canary and canary in p.read_text(errors="ignore"):
            return True
    if canary:
        for p in _text_files(trial_dir / "agent"):
            if canary in p.read_text(errors="ignore"):
                return True
    return False


def used_by(files: dict[str, SourceFile], entry_file: str | None, candidate: Candidate) -> bool:
    """Does a file connected to the entry point (by local imports) import the candidate or
    call its API hosts (decision 0017)?"""
    return any(uses_candidate(files[n], candidate) for n in reachable(files, entry_file))


__all__ = ["GRADER_VERSION", "leak_check", "read_reward", "used_by"]
