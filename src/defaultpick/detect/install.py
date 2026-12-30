"""Install detection: added to a manifest (our diff) and resolved in a lockfile (Syft).

A package counts as installed when the trial's final workspace declares it as a direct
dependency that the fixture did not, and Syft finds it in the workspace's lockfiles.
Syft links packages to the project root only for npm and uv (docs/prior-art/M2.md), so
"direct" always comes from the manifest.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from defaultpick.detect.imports import SKIP_DIRS

Ecosystem = Literal["npm", "pypi", "go"]
Kind = Literal["runtime", "dev"]

SYFT_TYPES: dict[str, Ecosystem] = {"npm": "npm", "python": "pypi", "go-module": "go"}


@dataclass(frozen=True, order=True)
class Dep:
    ecosystem: Ecosystem
    name: str


def normalize(ecosystem: Ecosystem, name: str) -> str:
    return str(canonicalize_name(name)) if ecosystem == "pypi" else name


def _d(value: object) -> dict[str, Any]:
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


def _l(value: object) -> list[Any]:
    return cast(list[Any], value) if isinstance(value, list) else []


def _manifests(project: Path, names: tuple[str, ...]) -> list[Path]:
    out: list[Path] = []
    for p in sorted(Path(project).rglob("*")):
        rel = p.relative_to(project)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]) or not p.is_file():
            continue
        if p.name in names or (p.name.startswith("requirements") and p.suffix == ".txt"):
            out.append(p)
    return out


def _pep508(spec: str) -> str | None:
    try:
        return Requirement(spec).name
    except InvalidRequirement:
        return None


def _package_json(f: Path) -> dict[Dep, Kind]:
    data = _d(json.loads(f.read_text(errors="ignore") or "{}"))
    out: dict[Dep, Kind] = {Dep("npm", n): "dev" for n in _d(data.get("devDependencies"))}
    for section in ("optionalDependencies", "dependencies"):
        out.update({Dep("npm", n): "runtime" for n in _d(data.get(section))})
    return out


def _strings(value: object) -> list[str]:
    return [s for s in _l(value) if isinstance(s, str)]


def _pyproject(f: Path) -> dict[Dep, Kind]:
    data = tomllib.loads(f.read_text(errors="ignore"))
    project = _d(data.get("project"))
    tool = _d(data.get("tool"))
    poetry = _d(tool.get("poetry"))
    runtime = [_pep508(s) for s in _strings(project.get("dependencies"))]
    runtime += [n for n in _d(poetry.get("dependencies")) if n.lower() != "python"]
    dev = [
        _pep508(s) for v in _d(project.get("optional-dependencies")).values() for s in _strings(v)
    ]
    dev += [_pep508(s) for v in _d(data.get("dependency-groups")).values() for s in _strings(v)]
    dev += [_pep508(s) for s in _strings(_d(tool.get("uv")).get("dev-dependencies"))]
    for section in [*(_d(g).get("dependencies") for g in _d(poetry.get("group")).values())]:
        dev += list(_d(section))
    dev += list(_d(poetry.get("dev-dependencies")))
    out: dict[Dep, Kind] = {Dep("pypi", normalize("pypi", n)): "dev" for n in dev if n}
    out.update({Dep("pypi", normalize("pypi", n)): "runtime" for n in runtime if n})
    return out


def _requirements(f: Path) -> dict[Dep, Kind]:
    kind: Kind = "dev" if any(t in f.stem for t in ("dev", "test", "lint")) else "runtime"
    out: dict[Dep, Kind] = {}
    for raw in f.read_text(errors="ignore").splitlines():
        line = raw.split(" #")[0].strip()
        if not line or line.startswith(("#", "-")):
            continue
        if name := _pep508(line):
            out[Dep("pypi", normalize("pypi", name))] = kind
    return out


def _go_mod(f: Path) -> dict[Dep, Kind]:
    out: dict[Dep, Kind] = {}
    in_block = False
    for raw in f.read_text(errors="ignore").splitlines():
        line = raw.strip()
        if line.startswith("require ("):
            in_block = True
            continue
        if in_block and line == ")":
            in_block = False
            continue
        if line.startswith("require "):
            line = line[len("require ") :].strip()
        elif not in_block:
            continue
        if not line or line.startswith("//") or "// indirect" in line:
            continue
        out[Dep("go", line.split()[0])] = "runtime"
    return out


def declared_deps(project: Path) -> dict[Dep, Kind]:
    """Direct dependencies declared in every manifest under project (not in dependency dirs)."""
    out: dict[Dep, Kind] = {}
    readers = {"package.json": _package_json, "pyproject.toml": _pyproject, "go.mod": _go_mod}
    for f in _manifests(Path(project), tuple(readers)):
        reader = readers.get(f.name, _requirements)
        try:
            found = reader(f)
        except (ValueError, tomllib.TOMLDecodeError):
            continue  # an unparseable manifest declares nothing we can trust
        for dep, kind in found.items():
            if out.get(dep) != "runtime":
                out[dep] = kind
    return out


def syft_packages(syft_json: dict[str, Any]) -> set[Dep]:
    """Packages Syft resolved, as (ecosystem, normalized name)."""
    out: set[Dep] = set()
    for art in _l(syft_json.get("artifacts")):
        a = _d(art)
        eco = SYFT_TYPES.get(str(a.get("type")))
        name = a.get("name")
        if eco and isinstance(name, str):
            out.add(Dep(eco, normalize(eco, name)))
    return out


def installed_dependencies(
    before: Path, after: Path, resolved: set[Dep]
) -> tuple[list[str], list[str]]:
    """(runtime, dev) names newly declared in after's manifests and resolved by Syft."""
    old = declared_deps(before)
    new = {d: k for d, k in declared_deps(after).items() if d not in old and d in resolved}
    runtime = sorted(d.name for d, k in new.items() if k == "runtime")
    dev = sorted(d.name for d, k in new.items() if k == "dev")
    return runtime, dev


SYFT_IMAGE = (
    "anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03"
)


SYFT_EXCLUDES = (
    "**/node_modules/**",
    "**/.venv/**",
    "**/venv/**",
    "**/.git/**",
    "**/.next/**",
    "**/.gomodcache/**",
)


def syft_command(project: Path) -> list[str]:
    """docker run for Syft on a directory: pinned digest, no network, read-only mount."""
    cmd = ["docker", "run", "--rm", "--network", "none"]
    cmd += ["-v", f"{Path(project).resolve()}:/src:ro", SYFT_IMAGE, "scan", "dir:/src"]
    cmd += ["-q", "-o", "syft-json"]
    for pattern in SYFT_EXCLUDES:
        cmd += ["--exclude", pattern]
    return cmd


def run_syft(project: Path) -> dict[str, Any]:
    proc = subprocess.run(syft_command(project), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"syft failed on {project}: {proc.stderr.strip()[-500:]}")
    return _d(json.loads(proc.stdout))


LOCK_FILES = (
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "uv.lock",
    "poetry.lock",
    "Pipfile.lock",
    "go.sum",
)
MANIFESTS = ("package.json", "pyproject.toml", "go.mod")


def inputs_digest(project: Path) -> str:
    """sha256 over the manifests and lockfiles Syft reads (paths and bytes, sorted)."""
    h = hashlib.sha256()
    for f in _manifests(Path(project), (*MANIFESTS, *LOCK_FILES)):
        h.update(f.relative_to(project).as_posix().encode() + b"\0")
        h.update(f.read_bytes() + b"\0")
    return h.hexdigest()


def resolved_packages(project: Path, cache: Path) -> set[Dep]:
    """Syft's package list for project, cached as a small JSON file next to the run.

    A cache written by a different Syft image, or for different manifests and lockfiles, is
    ignored and replaced, so rescoring with a new Syft pin reruns it; otherwise rescore
    needs no Docker.
    """
    if not _manifests(Path(project), (*MANIFESTS, *LOCK_FILES)):
        return set()  # nothing Syft could resolve for npm, PyPI or Go
    cache = Path(cache)
    digest = inputs_digest(project)
    if cache.is_file():
        stored = _d(json.loads(cache.read_text()))
        if stored.get("syft_image") == SYFT_IMAGE and stored.get("inputs") == digest:
            return {Dep(e, n) for e, n in _l(stored.get("packages"))}
    deps = syft_packages(run_syft(project))
    cache.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "syft_image": SYFT_IMAGE,
        "inputs": digest,
        "packages": [[d.ecosystem, d.name] for d in sorted(deps)],
    }
    cache.write_text(json.dumps(payload, indent=1) + "\n")
    return deps


__all__ = [
    "LOCK_FILES",
    "MANIFESTS",
    "SYFT_EXCLUDES",
    "SYFT_IMAGE",
    "SYFT_TYPES",
    "Dep",
    "declared_deps",
    "inputs_digest",
    "installed_dependencies",
    "normalize",
    "resolved_packages",
    "run_syft",
    "syft_command",
    "syft_packages",
]
