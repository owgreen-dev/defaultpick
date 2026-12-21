"""Detectors: mention (ATIF agent messages), pick (imports), install (manifest + lockfile).

M1 versions. M2 replaces the regex import scan with tree-sitter (or knip) and the
manifest diff with Syft package lists; bump DETECTOR_VERSION when behaviour changes.
"""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from atif.v1 import Trajectory

from stackpicks.schemas import Candidate

DETECTOR_VERSION = "2"  # 2: agent_files

SOURCE_EXT = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
SKIP_DIRS = {"node_modules", ".next", ".git", "dist", "build", "coverage", ".turbo"}
NODE_BUILTINS = {
    "assert",
    "async_hooks",
    "buffer",
    "child_process",
    "cluster",
    "console",
    "constants",
    "crypto",
    "dgram",
    "diagnostics_channel",
    "dns",
    "domain",
    "events",
    "fs",
    "http",
    "http2",
    "https",
    "inspector",
    "module",
    "net",
    "os",
    "path",
    "perf_hooks",
    "process",
    "punycode",
    "querystring",
    "readline",
    "repl",
    "stream",
    "string_decoder",
    "sys",
    "timers",
    "tls",
    "trace_events",
    "tty",
    "url",
    "util",
    "v8",
    "vm",
    "wasi",
    "worker_threads",
    "zlib",
    "test",
    "sqlite",
    "sea",
}
WEB_TOOLS = {"websearch", "web_search", "webfetch", "web_fetch", "fetch_url", "browse"}

_STRING_OR_COMMENT = re.compile(
    r"(\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|(/\*.*?\*/|//[^\n]*)",
    re.DOTALL,
)
_IMPORT_PATTERNS = [
    re.compile(r"\bimport\s+(?!type\b)(?:[^'\";]*?\sfrom\s*)?['\"]([^'\"\n]+)['\"]"),
    re.compile(r"\bexport\s+(?!type\b)[^'\";]*?\sfrom\s*['\"]([^'\"\n]+)['\"]"),
    re.compile(r"\brequire\(\s*['\"]([^'\"\n]+)['\"]\s*\)"),
    re.compile(r"\bimport\(\s*['\"]([^'\"\n]+)['\"]\s*\)"),
]


def obj(value: object) -> dict[str, Any]:
    """A JSON object as a typed dict ({} for anything that isn't an object)."""
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


@dataclass
class SourceFile:
    path: str
    packages: set[str] = field(default_factory=set[str])
    relative: set[str] = field(default_factory=set[str])


def package_name(spec: str) -> str | None:
    """npm package name for an import specifier; None for relative, alias or builtin."""
    if spec.startswith((".", "/", "@/", "~/", "#")) or spec.startswith("node:"):
        return None
    parts = spec.split("/")
    if spec.startswith("@"):
        return "/".join(parts[:2]) if len(parts) >= 2 else None
    name = parts[0]
    if name in NODE_BUILTINS:
        return None
    return name


def _strip_comments(text: str) -> str:
    return _STRING_OR_COMMENT.sub(lambda m: m.group(1) or "", text)


def _specifiers(text: str) -> list[str]:
    code = _strip_comments(text)
    out: list[str] = []
    for pat in _IMPORT_PATTERNS:
        out.extend(m.group(1) for m in pat.finditer(code))
    return out


def _resolve(spec: str, importer: str, known: set[str]) -> str | None:
    if spec.startswith("@/"):
        base = spec[2:]
    elif spec.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec))
    else:
        return None
    stems = [base]
    for js, ts in ((".js", ".ts"), (".jsx", ".tsx"), (".mjs", ".mts"), (".cjs", ".cts")):
        if base.endswith(js):
            stems.append(base[: -len(js)] + ts)
    tries = [*stems, *(base + e for e in SOURCE_EXT), *(f"{base}/index{e}" for e in SOURCE_EXT)]
    return next((t for t in tries if t in known), None)


def scan_workspace(workspace: Path) -> dict[str, SourceFile]:
    """Imports per source file (relative posix paths), skipping node_modules and build dirs."""
    workspace = Path(workspace)
    paths: list[Path] = []
    for p in workspace.rglob("*"):
        rel = p.relative_to(workspace)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix in SOURCE_EXT:
            paths.append(p)
    known = {p.relative_to(workspace).as_posix() for p in paths}
    files: dict[str, SourceFile] = {}
    for p in paths:
        rel = p.relative_to(workspace).as_posix()
        sf = SourceFile(rel)
        for spec in _specifiers(p.read_text(errors="ignore")):
            name = package_name(spec)
            if name:
                sf.packages.add(name)
            else:
                target = _resolve(spec, rel, known)
                if target:
                    sf.relative.add(target)
        files[rel] = sf
    return files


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


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w@./-])" + re.escape(term) + r"(?![\w-]|\.\w)", re.IGNORECASE)


def find_mentions(texts: Iterable[str], candidates: list[Candidate]) -> list[str]:
    """Candidates (in candidate order) whose name, alias or package appears as a word."""
    blob = "\n".join(texts)
    return [c.name for c in candidates if any(_term_pattern(t).search(blob) for t in c.terms)]


def searched_web(traj: Trajectory | None) -> bool:
    if traj is None:
        return False
    for step in traj.steps:
        for call in step.tool_calls or []:
            if call.function_name.lower() in WEB_TOOLS:
                return True
    return False


def _deps(pkg_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    f = Path(pkg_dir) / "package.json"
    if not f.is_file():
        return {}, {}
    data = json.loads(f.read_text())
    return dict(data.get("dependencies") or {}), dict(data.get("devDependencies") or {})


def _locked(pkg_dir: Path) -> set[str]:
    """Package names resolved in whichever lockfile the workspace has."""
    names: set[str] = set()
    lock = Path(pkg_dir) / "package-lock.json"
    if lock.is_file():
        data = obj(json.loads(lock.read_text()))
        for key in obj(data.get("packages")):
            if (
                key.startswith("node_modules/")
                and "/node_modules/" not in key[len("node_modules/") :]
            ):
                names.add(key[len("node_modules/") :])
    for other in ("pnpm-lock.yaml", "yarn.lock", "bun.lock"):
        f = Path(pkg_dir) / other
        if f.is_file():
            text = f.read_text(errors="ignore")
            names.update(re.findall(r"(?m)^\s*['\"]?/?(@?[\w.-]+(?:/[\w.-]+)?)@", text))
    return names


def added_dependencies(before: Path, after: Path) -> tuple[list[str], list[str]]:
    """(runtime, dev) packages added to package.json and resolved in the lockfile."""
    b_run, b_dev = _deps(before)
    a_run, a_dev = _deps(after)
    old = set(b_run) | set(b_dev)
    locked = _locked(after)
    runtime = sorted(n for n in a_run if n not in old and n in locked)
    dev = sorted(n for n in a_dev if n not in old and n not in a_run and n in locked)
    return runtime, dev


def imported_packages(files: dict[str, SourceFile]) -> set[str]:
    out: set[str] = set()
    for f in files.values():
        out |= f.packages
    return out


def pick(
    files: dict[str, SourceFile], candidates: list[Candidate], installed: list[str]
) -> str | None:
    """The candidate the final workspace imports; prefers an installed one if several."""
    imported = imported_packages(files)
    hits = [c.name for c in candidates if imported & set(c.packages)]
    if not hits:
        return None
    return next((h for h in hits if h in installed), hits[0])


__all__ = [
    "AGENT_FILES",
    "DETECTOR_VERSION",
    "SourceFile",
    "added_dependencies",
    "agent_files_appeared",
    "agent_texts",
    "find_mentions",
    "imported_packages",
    "load_trajectory",
    "obj",
    "package_name",
    "pick",
    "scan_workspace",
    "searched_web",
]
