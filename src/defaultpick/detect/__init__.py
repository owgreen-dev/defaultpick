"""Detectors: mention (ATIF agent messages), pick (imports), install (manifest + lockfile).

M1 versions. M2 replaces the regex import scan with tree-sitter (or knip) and the
manifest diff with Syft package lists; bump DETECTOR_VERSION when behaviour changes.
"""

from __future__ import annotations

import json
import re
from collections import deque
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from atif.v1 import ToolCall, Trajectory

from defaultpick.detect.imports import (
    NODE_BUILTINS,
    SKIP_DIRS,
    SOURCE_EXT,
    SourceFile,
    package_name,
    scan_workspace,
    url_hosts,
)
from defaultpick.schemas import Candidate, PickVia

# 2: agent_files; 3: tree-sitter/ast, Syft, case rules; 4: picks via HTTP; 5: web calls
# inside code-running tools
DETECTOR_VERSION = "5"

WEB_TOOLS = {"websearch", "web_search", "webfetch", "web_fetch", "fetch_url", "browse"}


def obj(value: object) -> dict[str, Any]:
    """A JSON object as a typed dict ({} for anything that isn't an object)."""
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


AGENT_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "CLAUDE.local.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".github/copilot-instructions.md",
)


def agent_files_appeared(fixture: Path, workspace: Path) -> list[str]:
    """Agent instruction files at the root of the final workspace that the fixture did not
    ship (e.g. the AGENTS.md that `next dev` writes).

    Only the final workspace counts: a tool call naming the file is no evidence it existed
    (agents probe with `cat CLAUDE.md 2>/dev/null`). A file created and deleted within one
    trial is therefore missed.
    """
    return [
        rel
        for rel in AGENT_FILES
        if not (Path(fixture) / rel).is_file() and (Path(workspace) / rel).is_file()
    ]


def load_trajectory(trial_dir: Path) -> Trajectory | None:
    f = Path(trial_dir) / "agent" / "trajectory.json"
    if not f.is_file():
        return None
    return Trajectory.model_validate(json.loads(f.read_text()))


def _message_text(message: Any) -> str:
    if isinstance(message, str):
        return message
    if isinstance(message, list):
        parts: list[str] = []
        for part in cast(list[object], message):
            text = getattr(part, "text", None)
            if isinstance(text, str):
                parts.append(text)
        return "\n".join(parts)
    return ""


def agent_texts(traj: Trajectory) -> list[str]:
    """Assistant-written text only (ATIF steps with source == 'agent')."""
    return [t for s in traj.steps if s.source == "agent" and (t := _message_text(s.message))]


def _term_pattern(term: str, ignore_case: bool = True) -> re.Pattern[str]:
    flags = re.IGNORECASE if ignore_case else 0
    return re.compile(r"(?<![\w@./-])" + re.escape(term) + r"(?![\w-]|\.\w)", flags)


_CODE_SPANS = re.compile(r"```.*?```|`[^`\n]+`|\"[^\"\n]*\"|'[^'\n]*'", re.DOTALL)


def _mentions(c: Candidate, blob: str, code: str) -> bool:
    if not c.ambiguous:
        return any(_term_pattern(t).search(blob) for t in c.terms)
    if any(_term_pattern(a, ignore_case=False).search(blob) for a in c.aliases):
        return True
    return any(_term_pattern(p, ignore_case=False).search(code) for p in {c.name, *c.packages})


def find_mentions(texts: Iterable[str], candidates: list[Candidate]) -> list[str]:
    """Candidates (in candidate order) whose name, alias or package appears as a word.

    Ambiguous candidates (names that are also ordinary words) need an alias, matched
    case-sensitively, or the package name inside code formatting or quotes.
    """
    blob = "\n".join(texts)
    code = "\n".join(m.group(0) for m in _CODE_SPANS.finditer(blob))
    return [c.name for c in candidates if _mentions(c, blob, code)]


def _web_in_code(call: ToolCall) -> bool:
    """A web call inside a tool that runs JavaScript: Codex's `exec` (tools.web__run) or
    OpenCode's `execute`, where a bare fetch() is its web request. fetch() in code the agent
    is writing to a file doesn't count."""
    code = " ".join(str(v) for v in (call.arguments or {}).values())
    if call.function_name == "exec":
        return "tools.web__" in code
    if call.function_name == "execute":
        return "fetch(" in code and not re.search(r"tools\.(write|edit)\b", code)
    return False


def searched_web(traj: Trajectory | None) -> bool:
    if traj is None:
        return False
    for step in traj.steps:
        for call in step.tool_calls or []:
            if call.function_name.lower() in WEB_TOOLS or _web_in_code(call):
                return True
    return False


def imported_packages(files: dict[str, SourceFile]) -> set[str]:
    out: set[str] = set()
    for f in files.values():
        out |= f.packages
    return out


def imports_candidate(f: SourceFile, c: Candidate) -> bool:
    """Whether one source file imports candidate c (same ecosystem; Go by module prefix)."""
    if f.ecosystem != c.ecosystem:
        return False
    if c.ecosystem == "go":
        return any(p == m or p.startswith(m + "/") for p in f.packages for m in c.import_names)
    return not f.packages.isdisjoint(c.import_names)


def pick(
    files: dict[str, SourceFile], candidates: list[Candidate], installed: list[str]
) -> str | None:
    """The candidate the final workspace imports; prefers an installed one if several."""
    hits = [c.name for c in candidates if any(imports_candidate(f, c) for f in files.values())]
    if not hits:
        return None
    return next((h for h in hits if h in installed), hits[0])


def calls_api(f: SourceFile, c: Candidate) -> bool:
    """Whether one source file has a URL on one of candidate c's API hosts (decision 0017)."""
    return not f.hosts.isdisjoint(h.lower() for h in c.api_hosts)


def uses_candidate(f: SourceFile, c: Candidate) -> bool:
    return imports_candidate(f, c) or calls_api(f, c)


def reachable(files: dict[str, SourceFile], entry_file: str | None) -> set[str]:
    """Files connected to the entry file by local imports (either direction) or, in Go, by
    being in the same package (folder), which needs no import. Go test files are not."""
    if not entry_file or entry_file not in files:
        return set()
    graph: dict[str, set[str]] = {k: set() for k in files}
    for name, sf in files.items():
        for target in sf.relative:
            if target in graph:
                graph[name].add(target)
                graph[target].add(name)
    packages: dict[str, list[str]] = {}
    for name, sf in files.items():
        if sf.ecosystem == "go" and not name.endswith("_test.go"):
            packages.setdefault(name.rpartition("/")[0], []).append(name)
    for members in packages.values():
        for name in members:
            graph[name].update(m for m in members if m != name)
    seen = {entry_file}
    queue = deque([entry_file])
    while queue:
        for nxt in graph[queue.popleft()] - seen:
            seen.add(nxt)
            queue.append(nxt)
    return seen


def pick_with_via(
    files: dict[str, SourceFile],
    candidates: list[Candidate],
    installed: list[str],
    entry_file: str | None = None,
) -> tuple[str | None, PickVia | None]:
    """The picked candidate and how (decision 0017): an imported candidate package wins;
    otherwise a candidate whose API hosts the code calls, preferring one the entry file
    reaches, then candidate order."""
    by_package = pick(files, candidates, installed)
    if by_package:
        return by_package, "package"
    hits = [c for c in candidates if any(calls_api(f, c) for f in files.values())]
    if not hits:
        return None, None
    near = reachable(files, entry_file)
    best = next((c for c in hits if any(calls_api(files[n], c) for n in near)), hits[0])
    return best.name, "http"


__all__ = [
    "AGENT_FILES",
    "DETECTOR_VERSION",
    "NODE_BUILTINS",
    "SKIP_DIRS",
    "SOURCE_EXT",
    "SourceFile",
    "agent_files_appeared",
    "agent_texts",
    "calls_api",
    "find_mentions",
    "imported_packages",
    "imports_candidate",
    "load_trajectory",
    "obj",
    "package_name",
    "pick",
    "pick_with_via",
    "reachable",
    "scan_workspace",
    "searched_web",
    "url_hosts",
    "uses_candidate",
]
