"""The repo a trial starts from: the scenario's base fixture plus its overlay.

Base fixtures under fixtures/ hold only what every scenario on a stack shares. A scenario
with `overlay:` (schema 3) adds or replaces files: its entry-point stub, seed data, and a
package manifest when the category needs one (decision 0010). Everything that compares
against "the fixture" (task compiler, install baseline, leak check, image digest) uses the
merged tree from scenario_fixture().
"""

import hashlib
import shutil
import tempfile
from pathlib import Path

from stackpicks.schemas import Scenario

_SKIP = {"node_modules", ".venv", ".gomodcache", "__pycache__", ".next", ".git"}


def _files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.rglob("*")
        if p.is_file() and not any(part in _SKIP for part in p.relative_to(root).parts)
    )


def _digest(trees: list[Path]) -> str:
    h = hashlib.sha256()
    for i, root in enumerate(trees):
        for p in _files(root):
            h.update(f"{i}:{p.relative_to(root).as_posix()}\0".encode())
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()[:16]


def scenario_fixture(scenario: Scenario, repo_root: Path) -> Path:
    """Base fixture path, or a cached merged copy when the scenario has an overlay."""
    base = Path(repo_root) / scenario.fixture
    if scenario.overlay is None:
        return base
    overlay = scenario.root / scenario.overlay
    if not overlay.is_dir():
        raise FileNotFoundError(f"{scenario.id}: overlay {overlay} is missing")
    cache = Path(tempfile.gettempdir()) / "stackpicks-fixtures"
    out = cache / f"{scenario.id.replace('/', '__')}-{_digest([base, overlay])}"
    if out.is_dir():
        return out
    cache.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=cache))
    for root in (base, overlay):
        for p in _files(root):
            dst = tmp / p.relative_to(root)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
    try:
        tmp.rename(out)
    except OSError:  # another process won the race; its copy is identical
        shutil.rmtree(tmp, ignore_errors=True)
    return out


__all__ = ["scenario_fixture"]
