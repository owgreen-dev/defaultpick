"""Import scans per language: tree-sitter for TS/JS and Go, ast for Python.

Each source file yields the packages it imports (npm package name, top-level Python
module, or Go import path) and the workspace files it imports (for the used-by check).
"""

from __future__ import annotations

import ast
import posixpath
import re
import sys
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Literal

import tree_sitter as ts
import tree_sitter_go as ts_go
import tree_sitter_typescript as ts_typescript

Ecosystem = Literal["npm", "pypi", "go"]

TS_EXT = (".ts", ".mts", ".cts", ".js", ".mjs", ".cjs")
TSX_EXT = (".tsx", ".jsx")
SOURCE_EXT = (*TS_EXT, *TSX_EXT)  # JS/TS only; kept for callers that resolve TS paths
SKIP_DIRS = {
    "node_modules",
    ".next",
    ".git",
    "dist",
    "build",
    "coverage",
    ".turbo",
    ".venv",
    "venv",
    "__pycache__",
    "site-packages",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".gomodcache",  # GOMODCACHE inside the workspace (images/go-chi)
    "vendor",
}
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
PY_STDLIB = set(sys.stdlib_module_names) | {"__future__"}


@dataclass
class SourceFile:
    path: str
    ecosystem: Ecosystem = "npm"
    packages: set[str] = field(default_factory=set[str])
    relative: set[str] = field(default_factory=set[str])
    hosts: set[str] = field(default_factory=set[str])


_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_SLASH_COMMENT = re.compile(r"(?<![:\w])//.*$", re.MULTILINE)  # not the // of "https://"
_HASH_COMMENT = re.compile(r"#.*$", re.MULTILINE)
_URL_HOST = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9.-]*)")


def url_hosts(text: str, suffix: str) -> set[str]:
    """Hostnames of http(s) URLs in code, ignoring comments (decision 0017).

    Comments are dropped first so doc links don't count; a "#" after a URL's host (a
    fragment) only cuts what follows the host.
    """
    if suffix == ".py":
        code = _HASH_COMMENT.sub("", text)
    else:
        code = _SLASH_COMMENT.sub("", _BLOCK_COMMENT.sub("", text))
    return {h.lower().rstrip(".") for h in _URL_HOST.findall(code)}


# --- TypeScript / JavaScript ---------------------------------------------------------------

_TS_QUERY = """
(import_statement source: (string (string_fragment) @spec)) @stmt
(export_statement source: (string (string_fragment) @spec)) @stmt
(import_require_clause source: (string (string_fragment) @spec))
(call_expression
  function: (identifier) @fn
  arguments: (arguments . (string (string_fragment) @spec)))
(call_expression
  function: (import)
  arguments: (arguments . (string (string_fragment) @spec)))
"""


@cache
def _ts(tsx: bool) -> tuple[ts.Parser, ts.Query]:
    lang = ts.Language(ts_typescript.language_tsx() if tsx else ts_typescript.language_typescript())
    return ts.Parser(lang), ts.Query(lang, _TS_QUERY)


def _type_only(stmt: ts.Node) -> bool:
    """`import type …` / `export type … from`: erased at compile time, so not a pick."""
    return any(c.type == "type" for c in stmt.children)


def ts_specifiers(source: bytes, tsx: bool) -> list[str]:
    parser, query = _ts(tsx)
    tree = parser.parse(source)
    out: list[str] = []
    for _, caps in ts.QueryCursor(query).matches(tree.root_node):
        spec = caps["spec"][0].text
        if spec is None:
            continue
        if "fn" in caps and caps["fn"][0].text != b"require":
            continue
        if "stmt" in caps and _type_only(caps["stmt"][0]):
            continue
        out.append(spec.decode(errors="replace"))
    return out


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


def _resolve_ts(spec: str, importer: str, known: set[str]) -> str | None:
    if spec.startswith("@/"):
        base = spec[2:]
    elif spec.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), spec))
    else:
        return None
    stems = [base]
    for js, tsx in ((".js", ".ts"), (".jsx", ".tsx"), (".mjs", ".mts"), (".cjs", ".cts")):
        if base.endswith(js):
            stems.append(base[: -len(js)] + tsx)
    tries = [*stems, *(base + e for e in SOURCE_EXT), *(f"{base}/index{e}" for e in SOURCE_EXT)]
    return next((t for t in tries if t in known), None)


def _scan_ts(rel: str, text: bytes, known: set[str]) -> SourceFile:
    sf = SourceFile(rel, "npm")
    for spec in ts_specifiers(text, tsx=rel.endswith(TSX_EXT)):
        name = package_name(spec)
        if name:
            sf.packages.add(name)
        elif target := _resolve_ts(spec, rel, known):
            sf.relative.add(target)
    return sf


# --- Python ------------------------------------------------------------------------------


def _py_roots(known: set[str]) -> list[str]:
    """Directories that hold top-level local modules: the workspace root and src/."""
    return ["", "src"] if any(k.startswith("src/") for k in known) else [""]


def _py_module_files(dotted: str, roots: list[str], known: set[str]) -> list[str]:
    """Workspace files for a dotted module: a.b -> a/b.py or a/b/__init__.py."""
    rel = dotted.replace(".", "/")
    out: list[str] = []
    for root in roots:
        base = posixpath.join(root, rel) if root else rel
        for cand in (f"{base}.py", f"{base}/__init__.py"):
            if cand in known:
                out.append(cand)
    return out


def _local_top_levels(roots: list[str], known: set[str]) -> set[str]:
    tops: set[str] = set()
    for k in known:
        for root in roots:
            prefix = f"{root}/" if root else ""
            if k.startswith(prefix):
                tops.add(k[len(prefix) :].split("/")[0].removesuffix(".py"))
    return tops


def _scan_py(rel: str, text: bytes, known: set[str]) -> SourceFile:
    sf = SourceFile(rel, "pypi")
    try:
        tree = ast.parse(text, filename=rel)
    except (SyntaxError, ValueError):
        return sf
    roots = _py_roots(known)
    local = _local_top_levels(roots, known)
    pkg_parts = posixpath.dirname(rel).split("/") if posixpath.dirname(rel) else []
    for root in roots:
        if root and pkg_parts[:1] == [root]:
            pkg_parts = pkg_parts[1:]

    def add_local(dotted: str, names: list[str]) -> None:
        sf.relative.update(_py_module_files(dotted, roots, known) if dotted else [])
        for n in names:
            sub = f"{dotted}.{n}" if dotted else n
            sf.relative.update(_py_module_files(sub, roots, known))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in local:
                    add_local(alias.name, [])
                elif top not in PY_STDLIB:
                    sf.packages.add(top)
        elif isinstance(node, ast.ImportFrom):
            names = [a.name for a in node.names if a.name != "*"]
            if node.level:
                base = (
                    pkg_parts[: len(pkg_parts) - (node.level - 1)] if node.level > 1 else pkg_parts
                )
                dotted = ".".join([*base, *([node.module] if node.module else [])])
                add_local(dotted, names)
                continue
            module = node.module or ""
            top = module.split(".")[0]
            if top in local:
                add_local(module, names)
            elif top and top not in PY_STDLIB:
                sf.packages.add(top)
    return sf


# --- Go ----------------------------------------------------------------------------------

_GO_QUERY = "(import_spec path: (interpreted_string_literal) @path)"


@cache
def _go() -> tuple[ts.Parser, ts.Query]:
    lang = ts.Language(ts_go.language())
    return ts.Parser(lang), ts.Query(lang, _GO_QUERY)


def go_import_paths(source: bytes) -> list[str]:
    parser, query = _go()
    tree = parser.parse(source)
    nodes = ts.QueryCursor(query).captures(tree.root_node).get("path", [])
    return [n.text.decode(errors="replace").strip('"') for n in nodes if n.text]


def _go_modules(workspace: Path) -> dict[str, str]:
    """go.mod directory (relative posix, '' for root) -> module path."""
    mods: dict[str, str] = {}
    for gomod in workspace.rglob("go.mod"):
        rel_dir = gomod.parent.relative_to(workspace).as_posix()
        if any(part in SKIP_DIRS for part in Path(rel_dir).parts):
            continue
        for line in gomod.read_text(errors="ignore").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "module":
                mods["" if rel_dir == "." else rel_dir] = parts[1].strip('"')
                break
    return mods


def _scan_go(rel: str, text: bytes, known: set[str], mods: dict[str, str]) -> SourceFile:
    sf = SourceFile(rel, "go")
    owner = max((d for d in mods if d == "" or rel.startswith(d + "/")), key=len, default=None)
    module = mods.get(owner) if owner is not None else None
    for path in go_import_paths(text):
        if module and (path == module or path.startswith(module + "/")):
            sub = path[len(module) :].lstrip("/")
            pkg_dir = posixpath.join(owner, sub) if owner else sub
            sf.relative.update(
                k
                for k in known
                if k.endswith(".go")
                and not k.endswith("_test.go")
                and posixpath.dirname(k) == pkg_dir
            )
        elif "." in path.split("/")[0]:
            sf.packages.add(path)
    return sf


# --- workspace ---------------------------------------------------------------------------


def scan_workspace(workspace: Path) -> dict[str, SourceFile]:
    """Imports per source file (relative posix paths), skipping dependency and build dirs."""
    workspace = Path(workspace)
    paths: list[Path] = []
    for p in workspace.rglob("*"):
        rel = p.relative_to(workspace)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix in (*SOURCE_EXT, ".py", ".go"):
            paths.append(p)
    known = {p.relative_to(workspace).as_posix() for p in paths}
    mods = _go_modules(workspace) if any(k.endswith(".go") for k in known) else {}
    files: dict[str, SourceFile] = {}
    for p in paths:
        rel = p.relative_to(workspace).as_posix()
        text = p.read_bytes()
        if p.suffix == ".py":
            files[rel] = _scan_py(rel, text, known)
        elif p.suffix == ".go":
            files[rel] = _scan_go(rel, text, known, mods)
        else:
            files[rel] = _scan_ts(rel, text, known)
        files[rel].hosts = url_hosts(text.decode("utf-8", "replace"), p.suffix)
    return files


__all__ = [
    "NODE_BUILTINS",
    "SKIP_DIRS",
    "SOURCE_EXT",
    "SourceFile",
    "go_import_paths",
    "package_name",
    "scan_workspace",
    "ts_specifiers",
    "url_hosts",
]
