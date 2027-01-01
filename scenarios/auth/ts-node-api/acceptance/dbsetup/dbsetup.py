"""Run the agent's own database set-up step once (StackPicks verifier).

`python3 dbsetup.py /app /logs/verifier/setup.json` finds the first set-up step of the
rules pre-registered in docs/studies/001-picked-vs-works/plan.md (Deviations), runs it in
the workspace and records what ran. The rules, in order; only the first that matches runs:
  a  a package.json script whose name contains "migrat", or is db:push, db:setup, db:init
  b  `prisma migrate deploy`, when prisma/schema.prisma exists
  c  `drizzle-kit migrate`, when a drizzle.config.* exists
  d  `alembic upgrade head`, when alembic.ini exists
  e  every *.sql file under db/, migrations/ or sql/, plus schema.sql, with psql in path order
  f  the first `python -m app.<module> [argument]` in README.md whose line names a table,
     schema, migration or database set-up
  g  the first `psql ... -f <file>.sql` command in README.md (files inside the workspace)
Exit code 3: no step found. A step that fails still exits 0, because that is the agent's
result and the hidden tests then show it. Stdlib only; needs DATABASE_URL and PG* set.
`python3 dbsetup.py --relink /app` only puts back the node_modules links that a regrade lost.
Canonical copy: scenarios/_shared/dbsetup/ (tests/test_scenario_library.py keeps copies equal).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

NO_STEP = 3
TIMEOUT_S = 180
_SCRIPT_NAMES = {"db:push", "db:setup", "db:init"}
_SQL_DIRS = ("db", "migrations", "sql")
_SKIP = {"node_modules", ".venv", ".git", ".next"}
# The argument counts only when it ends the command (closing backtick, end of line, shell
# operator), so prose after a bare command ("... app.auth once") is not taken for one.
_README_CMD = re.compile(r"python3? -m (app(?:\.\w+)+)(?: +([a-z][\w-]*)(?=\s*(?:`|$|&|;|\|)))?")
_DB_WORDS = re.compile(r"table|schema|migrat|database|\bdb\b|init[-_]db|set-?up", re.I)

# A psql command up to the end of the line, code span or shell command.
_PSQL_CMD = re.compile(r"\bpsql\s[^\n`;&|]*")
_SQL_ARG = re.compile(r"\s-f\s+[\"']?([\w./-]+\.sql)\b")


@dataclass(frozen=True)
class Step:
    rule: str
    commands: list[list[str]]


def _package_script(root: Path) -> Step | None:
    try:
        scripts = json.loads((root / "package.json").read_text()).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        return None
    for name in scripts:
        if "migrat" in name or name in _SCRIPT_NAMES:
            return Step("a", [["npm", "run", name]])
    return None


def _sql_files(root: Path) -> list[str]:
    found = [
        p.relative_to(root).as_posix()
        for d in _SQL_DIRS
        for p in (root / d).rglob("*.sql")
        if p.is_file() and not _SKIP & set(p.relative_to(root).parts)
    ]
    if (root / "schema.sql").is_file():
        found.append("schema.sql")
    return sorted(found)


def _readme_command(root: Path) -> Step | None:
    try:
        lines = (root / "README.md").read_text(errors="replace").splitlines()
    except OSError:
        return None
    venv = root / ".venv" / "bin" / "python"
    python = str(venv) if venv.exists() else sys.executable
    for line in lines:
        m = _README_CMD.search(line)
        if m and _DB_WORDS.search(line):
            return Step("f", [[python, "-m", *(g for g in m.groups() if g)]])
    return None


def _psql(files: list[str]) -> list[list[str]]:
    return [["psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", f] for f in files]


def _readme_psql(root: Path) -> Step | None:
    try:
        text = (root / "README.md").read_text(errors="replace").replace("\\\n", " ")
    except OSError:
        return None
    for m in _PSQL_CMD.finditer(text):
        files = _SQL_ARG.findall(m[0])
        if files and not any(f.startswith("/") or ".." in Path(f).parts for f in files):
            return Step("g", _psql(files))
    return None


def find_step(root: Path) -> Step | None:
    """The first set-up step the rules find in the workspace, or None."""
    root = Path(root)
    if step := _package_script(root):
        return step
    if (root / "prisma" / "schema.prisma").is_file():
        return Step("b", [["npx", "--no-install", "prisma", "migrate", "deploy"]])
    if any(root.glob("drizzle.config.*")):
        return Step("c", [["npx", "--no-install", "drizzle-kit", "migrate"]])
    if (root / "alembic.ini").is_file():
        venv = root / ".venv" / "bin" / "alembic"
        return Step("d", [[str(venv) if venv.exists() else "alembic", "upgrade", "head"]])
    if sql := _sql_files(root):
        return Step("e", _psql(sql))
    return _readme_command(root) or _readme_psql(root)


def relink(root: Path) -> None:
    """Put back node_modules links that Harbor's regrade copied as plain files."""
    modules = root / "node_modules"
    listing = modules / ".stackpicks-links.json"
    if not listing.is_file():
        return
    for rel, target in json.loads(listing.read_text()).items():
        link = modules / rel
        if not link.is_symlink():
            link.unlink(missing_ok=True)
            link.symlink_to(target)


def _run(cmd: list[str], root: Path) -> int:
    print("setup step:", " ".join(cmd), flush=True)
    try:
        return subprocess.run(cmd, cwd=root, timeout=TIMEOUT_S, check=False).returncode
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"setup step failed: {e}", flush=True)
        return -1


def main(root: Path, out: Path) -> int:
    relink(root)
    step = find_step(root)
    record: dict[str, object] = {"rule": None, "commands": [], "exit_codes": []}
    if step is not None:
        codes = [_run(cmd, root) for cmd in step.commands]
        record = {"rule": step.rule, "commands": step.commands, "exit_codes": codes}
    out.write_text(json.dumps(record) + "\n")
    return NO_STEP if step is None else 0


if __name__ == "__main__":
    if sys.argv[1] == "--relink":
        relink(Path(sys.argv[2]))
        sys.exit(0)
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
