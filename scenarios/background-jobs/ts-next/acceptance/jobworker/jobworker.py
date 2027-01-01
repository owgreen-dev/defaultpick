"""Start the agent's own job worker (StackPicks verifier, background-jobs scenarios).

`python3 jobworker.py /app /logs/verifier` is called only when the digest function returned
without an error but emails are still missing: code built on a job queue puts the emails in
the queue, and a separate worker process sends them. The worker is the one the agent
documents (decision 0026):
  1  the first command in README.md, in a code span, fenced block or indented block, that
     runs a job-queue tool (Celery, RQ, Huey, ...) or names a worker or consumer;
  2  otherwise the first package.json script whose name contains "worker".
Commands that run one job and exit (--once, --run, "digest") don't count: they would send
the emails themselves. Nothing goes through a shell. The worker keeps running in the
background; worker.json records the command and worker.log its output.
Exit code 3: no worker found, or it could not be started. Stdlib only.
Canonical copy: scenarios/_shared/jobworker/ (tests/test_scenario_library.py keeps copies equal).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

NO_WORKER = 3
_QUEUE_TOOLS = {
    "arq", "celery", "dramatiq", "huey_consumer", "huey_consumer.py", "procrastinate", "rq",
    "saq", "taskiq",
}  # fmt: skip
_RUNNERS = {"python", "python3", "node", "tsx", "npx", "npm", "go"}
_WORKER = re.compile(r"worker|consumer", re.I)
_ONE_OFF = re.compile(r"^-{1,2}(once|run|now)\b|\b(test|typecheck|lint|stop)\b", re.I)
_NOT_WORKER_TOOLS = {"pytest", "ruff", "mypy", "pyright"}
_SETTING = re.compile(r"([A-Za-z_]\w*)=(.*)", re.S)
_OPERATORS = set(";&|<>")


@dataclass(frozen=True)
class Worker:
    source: str
    argv: list[str]
    settings: dict[str, str] = field(default_factory=dict[str, str])


def _code(text: str) -> Iterator[str]:
    """Code spans and code-block lines of a Markdown file, in order."""
    fenced = False
    for line in text.replace("\\\n", " ").splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif fenced or line.startswith(("    ", "\t")):
            yield line.strip().removeprefix("$ ")
        else:
            yield from re.findall(r"`([^`]+)`", line)


def _words(code: str) -> list[str]:
    try:
        lexer = shlex.shlex(code, posix=True, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:  # unbalanced quotes
        return []
    for i, word in enumerate(words):
        if word[0:1] in _OPERATORS:
            return words[:i]
    return words


def _resolve(words: list[str], root: Path) -> list[str]:
    """The command as the verifier can run it: no uv, no downloads."""
    if words[:2] == ["uv", "run"]:
        words = words[2:]
        while words and words[0].startswith("-"):  # --frozen, --no-sync
            words = words[1:]
    if not words:
        return []
    for folder in (".venv/bin", "node_modules/.bin"):
        if (found := root / folder / words[0]).exists():
            return [str(found), *words[1:]]
    if words[0] == "npx":
        return ["npx", "--no-install", *(w for w in words[1:] if w not in {"--yes", "-y"})]
    return words


def _is_worker(argv: list[str]) -> bool:
    if not argv:
        return False
    tool, args = Path(argv[0]).name, argv[1:]
    if any(_ONE_OFF.search(a) for a in args) or _NOT_WORKER_TOOLS & set(args):
        return False
    if tool in _QUEUE_TOOLS:
        # These three have other subcommands too (celery beat, rq info, taskiq scheduler).
        return tool not in {"celery", "rq", "taskiq", "procrastinate"} or "worker" in args
    # "worker weekly-digest" runs that one job; "workers/weekly-digest.ts" is a worker.
    if any("digest" in a.lower() and not _WORKER.search(a) for a in args):
        return False
    return tool in _RUNNERS and any(_WORKER.search(a) for a in args)


def _from_readme(root: Path) -> Worker | None:
    try:
        text = (root / "README.md").read_text(errors="replace")
    except OSError:
        return None
    for code in _code(text):
        words, settings = _words(code), dict[str, str]()
        while words and (m := _SETTING.fullmatch(words[0])):
            settings[m[1]] = m[2]
            words = words[1:]
        argv = _resolve(words, root)
        if _is_worker(argv):
            return Worker("README.md", argv, settings)
    return None


def _from_package(root: Path) -> Worker | None:
    try:
        scripts = json.loads((root / "package.json").read_text(errors="replace"))["scripts"]
        names = list(scripts.keys())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    for name in names:
        if _is_worker(["npm", "run", name]) and not name.startswith("test"):
            return Worker("package.json", ["npm", "run", name])
    return None


def find_worker(root: Path) -> Worker | None:
    """The worker the agent documents, or None."""
    return _from_readme(Path(root)) or _from_package(Path(root))


def _relink(root: Path) -> None:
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


def main(root: Path, logs: Path) -> int:
    _relink(root)
    worker = find_worker(root)
    record: dict[str, object] = {"source": None, "argv": [], "pid": None}
    if worker is not None:
        print("starting the worker:", shlex.join(worker.argv), flush=True)
        record |= {"source": worker.source, "argv": worker.argv}
        with (logs / "worker.log").open("w") as log:
            try:
                # Its own session and output file, so the verifier never waits for it.
                record["pid"] = subprocess.Popen(
                    worker.argv,
                    cwd=root,
                    env=dict(os.environ) | worker.settings,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                ).pid
            except OSError as e:
                log.write(f"the worker could not be started: {e}\n")
    (logs / "worker.json").write_text(json.dumps(record) + "\n")
    return NO_WORKER if record["pid"] is None else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
