"""Shared fixtures: a fake `harbor` executable that replays golden trials."""

import json
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_M1 = ROOT / "traces" / "golden" / "m1"

FAKE_HARBOR = r'''#!{python}
"""Fake harbor: copies a golden trial into the job dir. Behaviour via env FAKE_HARBOR_*."""
import json, os, shutil, sys
from pathlib import Path
args = sys.argv[1:]
def opt(flag):
    return args[args.index(flag) + 1] if flag in args else None
import time
log = Path(os.environ["FAKE_HARBOR_LOG"])
started = time.time()
time.sleep(float(os.environ.get("FAKE_HARBOR_SLEEP", "0")))
with log.open("a") as fh:
    fh.write(json.dumps({{"argv": args, "env_keys": sorted(os.environ),
                         "vkey": os.environ.get("SP_VKEY"), "start": started,
                         "builder": os.environ.get("BUILDX_BUILDER"),
                         "end": time.time()}}) + "\n")
calls = sum(1 for _ in log.open())
agent = opt("-a")
name = "nop-untouched" if agent == "nop" else "oracle-bullmq"
src = Path(os.environ["FAKE_HARBOR_GOLDEN"]) / name
job = Path(opt("-o")) / opt("--job-name")
dst = job / "fake-task__abc123"
shutil.copytree(src, dst)
fail_first = int(os.environ.get("FAKE_HARBOR_FAIL_FIRST", "0"))
if calls <= fail_first:
    res = json.loads((dst / "result.json").read_text())
    res["exception_info"] = {{"exception_type": "RuntimeError", "exception_message": "docker",
                             "exception_traceback": "", "occurred_at": "2026-12-20T00:00:00Z"}}
    (dst / "result.json").write_text(json.dumps(res))
if str(calls) in os.environ.get("FAKE_HARBOR_USAGE_LIMIT_CALLS", "").split(","):
    res = json.loads((dst / "result.json").read_text())
    res["exception_info"] = {{"exception_type": "ApiUsageLimitError",
                             "exception_message": "You have reached your specified API usage "
                             "limits.", "exception_traceback": "",
                             "occurred_at": "2026-12-26T12:54:21Z"}}
    (dst / "result.json").write_text(json.dumps(res))
if str(calls) in os.environ.get("FAKE_HARBOR_DEAD_KEY_CALLS", "").split(","):
    res = json.loads((dst / "result.json").read_text())
    res["exception_info"] = {{"exception_type": "ApiRateLimitError",
                             "exception_message": "401 Unauthorized: litellm.AuthenticationError: "
                             "OpenAIException - Your API key has expired.",
                             "exception_traceback": "", "occurred_at": "2026-12-31T17:14:21Z"}}
    (dst / "result.json").write_text(json.dumps(res))
if str(calls) in os.environ.get("FAKE_HARBOR_BUDGET_CUT_CALLS", "").split(","):
    agent_log = dst / "agent" / "budget-cut.txt"
    agent_log.parent.mkdir(parents=True, exist_ok=True)
    agent_log.write_text('API Error: 422 {{"error":{{"message":"Budget has been exceeded! '
                         'Team=t-1","type":"budget_exceeded"}}}}')
if os.environ.get("FAKE_HARBOR_ARTIFACT_FAIL"):
    (dst / "trial.log").write_text("Failed to download artifact '/app' from service 'main' "
                                   "(best-effort)\n")
if os.environ.get("FAKE_HARBOR_NODE_MODULES"):
    nm = dst / "artifacts" / "workspace" / "node_modules" / "left-pad"
    nm.mkdir(parents=True, exist_ok=True)
    (nm / "index.js").write_text("module.exports = 1;")
(job / "result.json").write_text("{{}}")
'''


@pytest.fixture
def fake_harbor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    exe = tmp_path / "bin" / "harbor"
    exe.parent.mkdir()
    exe.write_text(FAKE_HARBOR.format(python=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("FAKE_HARBOR_LOG", str(tmp_path / "harbor-calls.jsonl"))
    monkeypatch.setenv("FAKE_HARBOR_GOLDEN", str(GOLDEN_M1))
    return exe


RECORDED_SYFT = Path(__file__).parent / "data" / "syft" / "recorded"


@pytest.fixture(autouse=True)
def _recorded_syft(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never run Syft: they get real Syft output recorded for the same manifests and
    lockfiles (scripts/record_syft.py). A missing recording fails the test."""
    from defaultpick.detect.install import inputs_digest

    def recorded(project: Path) -> dict[str, object]:
        f = RECORDED_SYFT / f"{inputs_digest(project)}.json"
        if not f.is_file():
            raise AssertionError(
                f"no recorded Syft output for {project}; "
                f"run: uv run python scripts/record_syft.py {project}"
            )
        return json.loads(f.read_text())

    monkeypatch.setattr("defaultpick.detect.install.run_syft", recorded)


@pytest.fixture(autouse=True)
def docker_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    """CLI tests use a fake harbor, so they must pass with Docker off. test_docker_check.py
    covers the check itself."""
    monkeypatch.setattr("defaultpick.cli.docker_problem", lambda: None)
