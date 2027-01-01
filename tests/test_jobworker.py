"""The verifier's job-worker starter (background-jobs scenarios; decision 0026)."""

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scenarios" / "_shared" / "jobworker" / "jobworker.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("jobworker", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["jobworker"] = mod
    spec.loader.exec_module(mod)
    return mod


jobworker = _load()


def _write(root: Path, rel: str, text: str = "x") -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


@pytest.mark.parametrize(
    ("readme", "argv"),
    [
        # The pilot trial that failed for lack of a worker.
        (
            "- `uv run huey_consumer app.worker.huey -w 4 -g TERM` starts the worker.",
            ["huey_consumer", "app.worker.huey", "-w", "4", "-g", "TERM"],
        ),
        (
            "```sh\nuv run celery -A app.jobs.celery_app worker --beat\n```",
            ["celery", "-A", "app.jobs.celery_app", "worker", "--beat"],
        ),
        # Named after the digest, but still a worker.
        (
            "`uv run celery -A app.jobs.weekly_digest worker`",
            ["celery", "-A", "app.jobs.weekly_digest", "worker"],
        ),
        ("`uv run dramatiq app.jobs.weekly_digest`", ["dramatiq", "app.jobs.weekly_digest"]),
        (
            "`npx tsx workers/weekly-digest.ts`",
            ["npx", "--no-install", "tsx", "workers/weekly-digest.ts"],
        ),
        ("    uv run dramatiq app.jobs.tasks  # starts it", ["dramatiq", "app.jobs.tasks"]),
        ("```\n$ uv run rq worker --with-scheduler\n```", ["rq", "worker", "--with-scheduler"]),
        ("`uv run arq app.jobs.main.WorkerSettings`", ["arq", "app.jobs.main.WorkerSettings"]),
        ("`npm run worker`", ["npm", "run", "worker"]),
        ("`npx tsx worker.ts`", ["npx", "--no-install", "tsx", "worker.ts"]),
        ("- `go run ./cmd/worker` starts it (see below)", ["go", "run", "./cmd/worker"]),
        ("`go run . worker`", ["go", "run", ".", "worker"]),
        ("```sh\ngo run ./cmd/worker && echo up\n```", ["go", "run", "./cmd/worker"]),
        ("`npm run worker; echo up`", ["npm", "run", "worker"]),
        ("`npm run worker>worker.log`", ["npm", "run", "worker"]),
    ],
)
def test_finds_the_worker_command_in_the_readme(
    tmp_path: Path, readme: str, argv: list[str]
) -> None:
    _write(tmp_path, "README.md", f"# Acme\n\n{readme}\n")
    found = jobworker.find_worker(tmp_path)
    assert found is not None and found.source == "README.md"
    assert found.argv == argv


def test_python_commands_run_in_the_apps_own_environment(tmp_path: Path) -> None:
    consumer = _write(tmp_path, ".venv/bin/huey_consumer")
    python = _write(tmp_path, ".venv/bin/python")
    _write(tmp_path, "README.md", "`uv run huey_consumer app.worker.huey`\n")
    assert jobworker.find_worker(tmp_path).argv[0] == str(consumer)
    _write(tmp_path, "README.md", "`uv run python -m app.worker`\n")
    assert jobworker.find_worker(tmp_path).argv == [str(python), "-m", "app.worker"]


def test_settings_before_the_command_are_kept(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "`QUEUE=mail LOG_LEVEL=info npm run worker`\n")
    found = jobworker.find_worker(tmp_path)
    assert found.argv == ["npm", "run", "worker"]
    assert found.settings == {"QUEUE": "mail", "LOG_LEVEL": "info"}


@pytest.mark.parametrize(
    "readme",
    [
        "The worker sends the emails.",  # prose, not a command
        "`app/worker.py` registers the jobs",  # a file name
        "`go run ./cmd/worker -run weekly-digest` runs one job now and exits",
        "`uv run python -m app.worker --once`",
        "`uv run python -m app.jobs.scheduler` starts the scheduler",  # sends nothing queued
        "`npm run job:weekly-digest` emails every user",
        "`docker compose up worker`",  # no Docker in the verifier
        "`uv run pytest tests/test_worker.py`",
        "`npm run worker",  # unclosed
        '`npm run "worker`',  # unbalanced quote
        "```sh\nrm -rf data/worker\n```",
    ],
)
def test_other_text_is_not_a_worker_command(tmp_path: Path, readme: str) -> None:
    _write(tmp_path, "README.md", readme + "\n")
    assert jobworker.find_worker(tmp_path) is None


def test_the_first_worker_command_wins(tmp_path: Path) -> None:
    lines = ["`npm run worker -- --once`", "`npm run worker:mail`", "`npx tsx worker.ts`"]
    _write(tmp_path, "README.md", "\n".join(lines) + "\n")
    assert jobworker.find_worker(tmp_path).argv == ["npm", "run", "worker:mail"]


def test_a_package_script_is_used_when_the_readme_names_none(tmp_path: Path) -> None:
    scripts = {"dev": "next dev", "test:worker": "vitest", "jobs:worker": "tsx worker.ts"}
    _write(tmp_path, "package.json", json.dumps({"scripts": scripts}))
    found = jobworker.find_worker(tmp_path)
    assert (found.source, found.argv) == ("package.json", ["npm", "run", "jobs:worker"])


@pytest.mark.parametrize("package", ["", "[]", '{"scripts": null}', '{"scripts": []}', "\xff{"])
def test_a_broken_package_json_names_no_worker(tmp_path: Path, package: str) -> None:
    _write(tmp_path, "package.json", package)
    assert jobworker.find_worker(tmp_path) is None


def _main(root: Path, logs: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), str(logs)],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_main_starts_the_worker_and_returns_at_once(tmp_path: Path) -> None:
    app, logs = tmp_path / "app", tmp_path / "logs"
    logs.mkdir()
    (app / ".venv" / "bin").mkdir(parents=True)
    (app / ".venv" / "bin" / "python").symlink_to(sys.executable)
    _write(app, "worker.py", "import time\nprint('up', flush=True)\ntime.sleep(60)\n")
    _write(app, "README.md", "`uv run python worker.py`\n")
    done = _main(app, logs)  # would time out if the worker held the output pipes
    assert done.returncode == 0, done.stderr
    record = json.loads((logs / "worker.json").read_text())
    try:
        assert record["source"] == "README.md"
        for _ in range(100):
            if "up" in (logs / "worker.log").read_text():
                break
            time.sleep(0.1)
        assert "up" in (logs / "worker.log").read_text()
    finally:
        os.killpg(record["pid"], 9)


def test_main_reports_when_there_is_no_worker(tmp_path: Path) -> None:
    done = _main(tmp_path, tmp_path)
    assert done.returncode == jobworker.NO_WORKER
    assert json.loads((tmp_path / "worker.json").read_text())["argv"] == []


def test_a_worker_that_cannot_start_is_recorded_not_raised(tmp_path: Path) -> None:
    _write(tmp_path, "README.md", "`uv run huey_consumer app.worker.huey`\n")  # not installed
    done = _main(tmp_path, tmp_path)
    assert done.returncode == jobworker.NO_WORKER
    assert "huey_consumer" in (tmp_path / "worker.log").read_text()
    assert "Traceback" not in done.stderr


@pytest.mark.parametrize("stack", ["ts-next", "py-fastapi", "go-chi"])
def test_background_jobs_scenarios_start_a_worker_when_emails_are_missing(stack: str) -> None:
    acceptance = ROOT / "scenarios" / "background-jobs" / stack / "acceptance"
    assert (acceptance / "jobworker" / "jobworker.py").read_bytes() == SCRIPT.read_bytes()
    harness = [p for p in acceptance.rglob("*") if p.suffix in {".mjs", ".py", ".go"}]
    assert any("/tests/jobworker/jobworker.py" in p.read_text() for p in harness)
