"""The repo a trial starts from: the scenario's base fixture plus its overlay.

Base fixtures under fixtures/ hold only what every scenario on a stack shares. A scenario
with `overlay:` (schema 3) adds or replaces files: its entry-point stub, seed data, and a
package manifest when the category needs one (decision 0010). Everything that compares
against "the fixture" (task compiler, install baseline, leak check, image digest) uses the
merged tree from scenario_fixture().
"""

import fcntl
import hashlib
import shutil
import tempfile
from pathlib import Path

from defaultpick.schemas import Scenario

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


def _merged(base: Path, overlay: Path) -> dict[str, Path]:
    """Relative path -> source file, overlay files replacing base files."""
    out: dict[str, Path] = {}
    for root in (base, overlay):
        for p in _files(root):
            out[p.relative_to(root).as_posix()] = p
    return out


def _intact(out: Path, want: dict[str, Path]) -> bool:
    """Does the cached copy still hold exactly the merged files? macOS purges old files
    under $TMPDIR but keeps the folders, so a cached copy can exist and be incomplete."""
    have = {p.relative_to(out).as_posix(): p for p in _files(out)}
    if have.keys() != want.keys():
        return False
    return all(have[k].read_bytes() == src.read_bytes() for k, src in want.items())


def scenario_fixture(scenario: Scenario, repo_root: Path) -> Path:
    """Base fixture path, or a cached merged copy when the scenario has an overlay."""
    base = Path(repo_root) / scenario.fixture
    if scenario.overlay is None:
        return base
    overlay = scenario.root / scenario.overlay
    if not overlay.is_dir():
        raise FileNotFoundError(f"{scenario.id}: overlay {overlay} is missing")
    want = _merged(base, overlay)
    cache = Path(tempfile.gettempdir()) / "defaultpick-fixtures"
    out = cache / f"{scenario.id.replace('/', '__')}-{_digest([base, overlay])}"
    if out.is_dir() and _intact(out, want):
        return out
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / f".{out.name}.lock").open("w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)  # the OS drops it when the file closes
        # Another trial may have built it meanwhile and be reading it: leave that copy alone.
        if not (out.is_dir() and _intact(out, want)):
            _build(out, want)
    return out


def _build(out: Path, want: dict[str, Path]) -> None:
    """Write the merged files to `out`, replacing a damaged copy. Call with the lock held."""
    tmp = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=out.parent))
    for rel, src in want.items():
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)


__all__ = ["scenario_fixture"]
