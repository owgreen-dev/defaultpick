"""Set-up rule (h): the hidden calls run inside the app's own start-up code (decision 0020)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APPSTART = ROOT / "scenarios/_shared/appstart/appstart.py"

# Stands in for FastAPI: appstart only uses app.router.lifespan_context.
MAIN = """
from contextlib import asynccontextmanager
from types import SimpleNamespace
from app import auth, feature_flags

@asynccontextmanager
async def lifespan(_):
    {start}
    yield
    {stop}

app = SimpleNamespace(router=SimpleNamespace(lifespan_context=lifespan))
"""
AUTH = """
import asyncio
READY = False
def start():
    global READY
    READY = True
def sign_up(email, password):
    if not READY:
        raise RuntimeError("not started")
    return {"id": "1", "email": email}
async def _aio(token):
    return {"id": READY, "email": token}
def current_user(token):
    return asyncio.run(_aio(token))
async def sign_in(email, password):
    return "token" if READY else None
"""
FLAGS = """
READY = False
def start():
    global READY
    READY = True
def is_new_checkout_enabled(user):
    return READY
"""


@pytest.fixture
def app(tmp_path: Path) -> Path:
    return _app(tmp_path)


def _app(
    root: Path, start: str = "auth.start(); feature_flags.start()", stop: str = "pass"
) -> Path:
    (root / "app").mkdir(exist_ok=True)
    (root / "app/__init__.py").write_text("")
    (root / "app/auth.py").write_text(AUTH)
    (root / "app/feature_flags.py").write_text(FLAGS)
    (root / "app/main.py").write_text(MAIN.format(start=start, stop=stop))
    return root


def _runner(
    scenario: str, script: str, root: Path, *args: str, start: bool = True
) -> dict[str, object]:
    """Runs the real hidden-test runner; it expects the workspace at /app, so the copy used
    here has that one path changed."""
    src = ROOT / "scenarios" / scenario / "acceptance"
    tests = root / "tests"
    (tests / "appstart").mkdir(parents=True, exist_ok=True)
    (tests / "appstart/appstart.py").write_bytes((src / "appstart/appstart.py").read_bytes())
    text = (src / script).read_text()
    assert '"/app"' in text
    (tests / script).write_text(text.replace('"/app"', repr(str(root))))
    env = {k: v for k, v in os.environ.items() if k != "STACKPICKS_APP_START"}
    if start:
        env["STACKPICKS_APP_START"] = "1"
    p = subprocess.run(
        [sys.executable, str(tests / script), *args],
        cwd=root, env=env, capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    line = next(x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@"))
    return json.loads(line.removeprefix("@@RESULT@@"))


def _auth(root: Path, *args: str, start: bool = True) -> dict[str, object]:
    return _runner("auth/py-fastapi", "run_auth.py", root, *args, start=start)


def test_auth_call_sees_what_start_up_prepared(app: Path) -> None:
    assert _auth(app, "sign_up", "d@example.com", "pw") == {
        "ok": True,
        "value": {"id": "1", "email": "d@example.com"},
    }


def test_auth_without_the_rule_does_not_start_the_app(app: Path) -> None:
    r = _auth(app, "sign_up", "d@example.com", "pw", start=False)
    assert r == {"ok": False, "error": "RuntimeError: not started"}


def test_async_function_runs_inside_start_up(app: Path) -> None:
    assert _auth(app, "sign_in", "d@example.com", "pw") == {"ok": True, "value": "token"}


def test_sync_function_that_uses_asyncio_run_still_works(app: Path) -> None:
    # FastAPI calls sync code in a worker thread, where asyncio.run is allowed.
    assert _auth(app, "current_user", "t") == {"ok": True, "value": {"id": "True", "email": "t"}}


def test_failing_start_up_is_reported(tmp_path: Path) -> None:
    root = _app(tmp_path, start="raise ValueError('no database')")
    r = _auth(root, "sign_up", "d@example.com", "pw")
    assert r == {"ok": False, "error": "ValueError: no database"}


def test_failing_shutdown_does_not_lose_the_result(tmp_path: Path) -> None:
    root = _app(tmp_path, start="auth.start()", stop="raise ValueError('late')")
    assert _auth(root, "sign_up", "d@example.com", "pw")["ok"] is True


@pytest.mark.parametrize("start", [True, False])
def test_flags_are_loaded_only_when_started(app: Path, start: bool) -> None:
    (app / "users.json").write_text('[{"id": "a"}, {"id": "b"}]')
    r = _runner(
        "feature-flags/py-fastapi", "run_flags.py", app, str(app / "users.json"), start=start
    )
    assert r == {"ok": True, "values": [start, start]}


def _detect(root: Path) -> tuple[int, dict[str, object] | None]:
    out = root / "setup.json"
    p = subprocess.run([sys.executable, str(APPSTART), str(root), str(out)], check=False)
    return p.returncode, json.loads(out.read_text()) if out.exists() else None


@pytest.mark.parametrize(
    "main",
    [
        "app = FastAPI(lifespan=lifespan)",
        '@app.on_event("startup")\ndef go(): ...',
        'app.add_event_handler("startup", go)',
    ],
)
def test_start_up_code_is_found(tmp_path: Path, main: str) -> None:
    (tmp_path / "app").mkdir()
    (tmp_path / "app/main.py").write_text(main)
    assert _detect(tmp_path) == (0, {"rule": "h", "commands": [], "exit_codes": []})


@pytest.mark.parametrize("main", ["app = FastAPI()", None])
def test_no_start_up_code(tmp_path: Path, main: str | None) -> None:
    (tmp_path / "app").mkdir()
    if main:
        (tmp_path / "app/main.py").write_text(main)
    code, _ = _detect(tmp_path)
    assert code == 3
