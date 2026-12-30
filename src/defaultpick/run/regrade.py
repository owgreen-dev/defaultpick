"""Re-run the hidden tests of a finished run on its saved workspaces ($0, no agent).

The runner deletes dependency folders after scoring, so each workspace gets them back from
the agent's own lockfile, installed in a container with the sandbox's pinned base image.
Work happens on a copy; the run's jobs/ folder is never changed. Results are stored per
trial, so a stopped regrade carries on where it was and `rescore` picks them up:
    <run>/regrade/<trial_id>/regrade.json          digest of the hidden tests, rewards
    <run>/regrade/<trial_id>/delivered/            verifier result on the code as delivered
    <run>/regrade/<trial_id>/after_setup/          same, after the agent's own set-up step
See docs/decisions/0020.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from collections import defaultdict
from collections.abc import Callable, Generator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from defaultpick.grade import read_reward
from defaultpick.paths import harbor_command
from defaultpick.plan import PlannedTrial
from defaultpick.run.runner import child_env, docker_builder
from defaultpick.run.score import infra_exception
from defaultpick.scenarios import compile_task
from defaultpick.schemas import RunManifest, Scenario, TrialRecord, load_scenario

SETUP_SERVICES = {"dbsetup", "appstart"}
SETUP_ENV = "STACKPICKS_SETUP_STEP=1"
LINKS_FILE = ".stackpicks-links.json"  # read by scenarios/_shared/dbsetup/dbsetup.py
DEPS_CACHE = Path.home() / ".cache" / "defaultpick" / "deps"

# stack prefix -> (files that decide the install, dependency folder, install command)
_NODE = (("package.json", "package-lock.json"), "node_modules", "npm ci --no-audit --no-fund")
_INSTALL: dict[str, tuple[tuple[str, ...], str, str]] = {
    "ts-next": _NODE,
    "ts-node-api": _NODE,
    "ts-vite-react": _NODE,
    "py-fastapi": (
        ("pyproject.toml", "uv.lock"),
        ".venv",
        "/usr/local/bin/python3 -m venv --copies --without-pip /app/.venv && uv sync --frozen",
    ),
    "go-chi": (("go.mod", "go.sum"), ".gomodcache", "go mod download"),
}
_INSTALL_ENV = {
    "HOME": "/tmp",
    "UV_PYTHON_DOWNLOADS": "never",
    "UV_LINK_MODE": "copy",
    "GOMODCACHE": "/app/.gomodcache",
    "GOTOOLCHAIN": "local",
    "GOFLAGS": "-modcacherw",
}

Verifier = Callable[[Path, Path, Path, bool], Path | None]
"""(job copy, task, output dir, run the set-up step) -> the new trial dir, None on failure."""
Restore = Callable[[Path, str], None]


class RestoreError(RuntimeError):
    """The workspace's dependencies could not be reinstalled."""


class RegradeBusyError(RuntimeError):
    """Another process is regrading this run."""


def has_setup(scenario: Scenario) -> bool:
    return not SETUP_SERVICES.isdisjoint(scenario.acceptance.services)


def tests_digest(task: Path) -> str:
    """Hash of the hidden tests and verifier image files a regrade ran."""
    h = hashlib.sha256()
    for p in sorted((task / "tests").rglob("*")):
        if p.is_file():
            h.update(p.relative_to(task).as_posix().encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


# --- dependencies ---------------------------------------------------------------------------


def lock_key(workspace: Path, stack: str) -> str:
    """Cache key: same manifest and lockfile, same installed dependencies."""
    h = hashlib.sha256(stack.encode())
    for name in _INSTALL[stack][0]:
        f = workspace / name
        if not f.is_file():
            raise RestoreError(f"{name} is missing, so dependencies can't be restored")
        h.update(name.encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:24]


def restore_dockerfile(repo_root: Path, stack: str) -> str:
    """The sandbox image cut down to its base and uv: enough to install dependencies."""
    text = (repo_root / "images" / stack / "Dockerfile").read_text()
    base = re.findall(r"^FROM .*$", text, re.M)[:1]
    uv = re.findall(r"^COPY --from=ghcr\.io/astral-sh/uv.*$", text, re.M)
    return "\n".join(base + uv) + "\n"


def _clone(src: Path, dst: Path) -> None:
    """Copy a tree; on macOS as APFS clones, which take no time or space."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        subprocess.run(["cp", "-Rc", str(src), str(dst)], check=True, capture_output=True)
    else:
        shutil.copytree(src, dst, symlinks=True)


def record_links(workspace: Path) -> None:
    """List node_modules' links for dbsetup.py: `harbor job regrade` copies them as plain
    files, and `npm run` needs node_modules/.bin to be links."""
    modules = workspace / "node_modules"
    if not modules.is_dir():
        return
    links: dict[str, str] = {}
    for p in sorted(modules.rglob(".bin/*")):
        if p.is_symlink() and not os.path.isabs(target := os.readlink(p)):
            links[p.relative_to(modules).as_posix()] = target
    (modules / LINKS_FILE).write_text(json.dumps(links) + "\n")


class DockerRestore:
    """Installs dependencies from the workspace's lockfile, one install per distinct lock."""

    def __init__(self, repo_root: Path, cache: Path = DEPS_CACHE) -> None:
        self.repo_root, self.cache = repo_root, cache
        self._guard = threading.Lock()
        self._locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)
        self._images: dict[str, str] = {}

    def _lock(self, name: str) -> threading.Lock:
        with self._guard:
            return self._locks[name]

    def _image(self, stack: str) -> str:
        with self._lock("image:" + stack):
            if stack not in self._images:
                text = restore_dockerfile(self.repo_root, stack)
                tag = (
                    f"defaultpick-restore-{stack}:{hashlib.sha256(text.encode()).hexdigest()[:12]}"
                )
                r = subprocess.run(
                    ["docker", "build", "-q", "-t", tag, "-"],
                    input=text,
                    capture_output=True,
                    text=True,
                    env=child_env(os.environ, None, docker_builder()),
                    check=False,
                )
                if r.returncode != 0:
                    raise RestoreError(f"restore image for {stack}: {r.stderr[-800:]}")
                self._images[stack] = tag
            return self._images[stack]

    def __call__(self, workspace: Path, stack: str) -> None:
        folder, command = _INSTALL[stack][1:]
        target = workspace / folder
        if target.exists():
            return
        key = lock_key(workspace, stack)
        cached = self.cache / f"{stack}-{key}" / folder
        with self._lock(key):
            if not cached.is_dir():
                self._install(workspace, stack, command)
                if not target.is_dir():  # e.g. a Go module without dependencies
                    target.mkdir()
                tmp = cached.parent.with_name(cached.parent.name + ".tmp")
                shutil.rmtree(tmp, ignore_errors=True)
                _clone(target, tmp / folder)
                tmp.rename(cached.parent)
                return
        _clone(cached, target)

    def _install(self, workspace: Path, stack: str, command: str) -> None:
        cmd = ["docker", "run", "--rm", "--memory", "3g", "--user", f"{os.getuid()}:{os.getgid()}"]
        cmd += ["-v", f"{workspace.resolve()}:/app", "-w", "/app"]
        for k, v in _INSTALL_ENV.items():
            cmd += ["-e", f"{k}={v}"]
        cmd += [self._image(stack), "sh", "-c", command]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, check=False)
        if r.returncode != 0:
            raise RestoreError(f"{command!r} failed: {(r.stderr or r.stdout)[-800:]}")


# --- the verifier ---------------------------------------------------------------------------


class HarborVerifier:
    """Runs `harbor job regrade`; logs go to <run>/logs."""

    def __init__(self, harbor: Path, logs: Path) -> None:
        self.harbor, self.logs = harbor, logs
        self.builder = docker_builder()

    def __call__(self, job_dir: Path, task_dir: Path, out_dir: Path, setup: bool) -> Path | None:
        name = "after-setup" if setup else "delivered"
        cmd = [str(self.harbor), "job", "regrade", str(job_dir), "-p", str(task_dir)]
        cmd += ["--job-name", name, "-o", str(out_dir), "-n", "1"]
        if setup:
            cmd += ["--ve", SETUP_ENV]
        with (self.logs / f"{task_dir.name}-regrade-{name}.log").open("w") as log:
            subprocess.run(
                cmd,
                env=child_env(os.environ, None, self.builder),
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=3600,
            )
        hits = sorted((out_dir / name).glob("*/result.json"))
        return hits[0].parent if hits else None


def _keep(trial_dir: Path, dst: Path) -> float:
    """Store the verifier's part of a regraded trial; returns its reward."""
    reward = read_reward(trial_dir)
    why = infra_exception(trial_dir)
    if why is not None or reward is None:
        raise RuntimeError(f"the verifier gave no result ({why or 'no reward'})")
    dst.mkdir(parents=True)
    shutil.copy2(trial_dir / "result.json", dst / "result.json")
    if (trial_dir / "verifier").is_dir():
        shutil.copytree(trial_dir / "verifier", dst / "verifier")
    return reward


def _regrade_one(
    rec: TrialRecord,
    scenario: Scenario,
    run_dir: Path,
    repo_root: Path,
    verifier: Verifier,
    restore: Restore,
) -> str:
    """Regrade one trial and store the result; returns a line to print."""
    assert rec.harbor_trial_dir is not None
    store = run_dir / "regrade" / rec.trial_id
    staging = run_dir / "regrade" / ".staging" / rec.trial_id
    shutil.rmtree(staging, ignore_errors=True)
    try:
        trial = PlannedTrial(
            trial_id=rec.trial_id,
            scenario_id=rec.scenario_id,
            prompt_id=rec.prompt_id,
            persona=rec.persona,
            agent=rec.agent,
            index=0,
            target=rec.target,
        )
        task = compile_task(scenario, trial, staging / "tasks", repo_root=repo_root)
        digest = tests_digest(task)
        meta_file = store / "regrade.json"
        if meta_file.is_file() and json.loads(meta_file.read_text())["tests_digest"] == digest:
            return "already regraded"
        source = run_dir / rec.harbor_trial_dir
        job = staging / "job" / source.parent.name
        _clone(source.parent, job)
        workspace = job / source.name / "artifacts" / "workspace"
        restore(workspace, scenario.stack)
        record_links(workspace)

        new = staging / "store"
        meta: dict[str, object] = {"tests_digest": digest, "after_setup": None}
        first = verifier(job, task, staging / "out", False)
        if first is None:
            raise RuntimeError("the verifier produced no trial")
        delivered = _keep(first, new / "delivered")
        meta["delivered"] = delivered
        if delivered < 1.0 and has_setup(scenario):
            second = verifier(job, task, staging / "out-setup", True)
            if second is None:
                raise RuntimeError("the verifier produced no trial for the set-up pass")
            meta["after_setup"] = _keep(second, new / "after_setup")
        (new / "regrade.json").write_text(json.dumps(meta, indent=2) + "\n")
        shutil.rmtree(store, ignore_errors=True)  # an older regrade with other tests
        new.rename(store)
        return f"delivered={delivered:g}, after_setup={meta['after_setup']}"
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@contextmanager
def _only_one(run_dir: Path) -> Generator[None]:
    """Hold the run's regrade lock; the OS drops it if the process dies."""
    (run_dir / "regrade").mkdir(exist_ok=True)
    with (run_dir / "regrade" / ".lock").open("w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise RegradeBusyError(f"{run_dir.name} is already being regraded") from e
        yield


def regrade_run(
    run_dir: Path,
    repo_root: Path,
    *,
    verifier: Verifier | None = None,
    restore: Restore | None = None,
    scenarios: Sequence[str] | None = None,
    concurrency: int = 1,
    echo: Callable[[str], None] = lambda _msg: None,
) -> list[str]:
    """Regrade a run's trials with the current hidden tests. Returns the ids of trials that
    could not be graded; they keep their earlier grade, and the next call tries them again."""
    run_dir = Path(run_dir).resolve()
    manifest = RunManifest.model_validate_json((run_dir / "manifest.json").read_text())
    by_id = {sid: load_scenario(repo_root / "scenarios" / sid) for sid in manifest.scenarios}
    records = [
        TrialRecord.model_validate_json(p.read_text())
        for p in sorted((run_dir / "trials").glob("*.json"))
    ]
    records = [
        r
        for r in records
        if r.harbor_trial_dir
        and r.status in ("done", "budget_exceeded")
        and (scenarios is None or r.scenario_id in scenarios)
    ]
    (run_dir / "logs").mkdir(exist_ok=True)
    run_verifier = verifier or HarborVerifier(harbor_command(), run_dir / "logs")
    run_restore = restore or DockerRestore(repo_root)
    failed: list[str] = []

    def one(item: tuple[int, TrialRecord]) -> None:
        n, rec = item
        try:
            line = _regrade_one(
                rec, by_id[rec.scenario_id], run_dir, repo_root, run_verifier, run_restore
            )
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            failed.append(rec.trial_id)
            line = f"NOT GRADED: {e}"
        echo(f"[{n}/{len(records)}] {rec.trial_id}: {line}")

    with _only_one(run_dir), ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(one, enumerate(records, 1)))
    return sorted(failed)


__all__ = [
    "DockerRestore",
    "HarborVerifier",
    "RegradeBusyError",
    "RestoreError",
    "has_setup",
    "lock_key",
    "record_links",
    "regrade_run",
    "restore_dockerfile",
    "tests_digest",
]
