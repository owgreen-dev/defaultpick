"""Import scans per language (M2): tree-sitter for TS/JS and Go, ast for Python."""

from pathlib import Path

from defaultpick.detect import pick, scan_workspace
from defaultpick.schemas import Candidate


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


# --- TypeScript / JavaScript --------------------------------------------------------------


def test_ts_ignores_import_text_in_jsx_and_member_require(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "app/page.tsx",
        'import { Queue } from "bullmq";\n'
        "export default function P() {\n"
        '  return <p>import x from "agenda"</p>;\n'
        "}\n"
        'const cfg = loader.require("node-cron");\n',
    )
    files = scan_workspace(tmp_path)
    assert files["app/page.tsx"].packages == {"bullmq"}
    assert files["app/page.tsx"].ecosystem == "npm"


def test_ts_multiline_and_mixed_type_imports(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "a.ts",
        "import {\n  Cron,\n  type CronOptions,\n} from 'croner';\n"
        'import type { Job } from "pg-boss";\n'
        'export type { X } from "bree";\n'
        "const t = `require('agenda')`;\n",
    )
    assert scan_workspace(tmp_path)["a.ts"].packages == {"croner"}


def test_ts_syntax_error_still_scans_valid_imports(tmp_path: Path) -> None:
    _write(tmp_path, "broken.ts", 'import { Queue } from "bullmq";\nconst = ;\n')
    assert scan_workspace(tmp_path)["broken.ts"].packages == {"bullmq"}


# --- Python ------------------------------------------------------------------------------


def test_python_imports(tmp_path: Path) -> None:
    _write(tmp_path, "pyproject.toml", '[project]\nname = "app"\n')
    _write(tmp_path, "app/__init__.py", "")
    _write(tmp_path, "app/db.py", "X = 1\n")
    _write(
        tmp_path,
        "app/jobs.py",
        "from __future__ import annotations\n"
        "import os, json\n"
        "import celery.schedules as cs\n"
        "from apscheduler.schedulers.background import BackgroundScheduler\n"
        "from . import db\n"
        "from .db import X\n"
        "from app import db as db2\n"
        "def later():\n"
        "    import rq\n"
        "try:\n"
        "    import ujson\n"
        "except ImportError:\n"
        "    pass\n"
        "s = 'import dramatiq'\n"
        "# import huey\n",
    )
    f = scan_workspace(tmp_path)["app/jobs.py"]
    assert f.ecosystem == "pypi"
    assert f.packages == {"celery", "apscheduler", "rq", "ujson"}
    assert f.relative == {"app/db.py", "app/__init__.py"}


def test_python_src_layout_and_syntax_error(tmp_path: Path) -> None:
    _write(tmp_path, "src/x12app/__init__.py", "")
    _write(tmp_path, "src/x12app/parse.py", "import x12sdk\nfrom x12app import util\n")
    _write(tmp_path, "src/x12app/util.py", "")
    _write(tmp_path, "bad.py", "import httpx\ndef (:\n")
    files = scan_workspace(tmp_path)
    assert files["src/x12app/parse.py"].packages == {"x12sdk"}
    # `from pkg import sub` runs pkg/__init__.py too
    assert files["src/x12app/parse.py"].relative == {
        "src/x12app/util.py",
        "src/x12app/__init__.py",
    }
    assert files["bad.py"].packages == set()  # unparseable: no evidence either way


def test_python_skips_venv(tmp_path: Path) -> None:
    _write(tmp_path, ".venv/lib/site-packages/x/__init__.py", "import requests\n")
    assert scan_workspace(tmp_path) == {}


# --- Go ----------------------------------------------------------------------------------


def test_go_imports(tmp_path: Path) -> None:
    _write(tmp_path, "go.mod", "module example.com/acme\n\ngo 1.27\n")
    _write(tmp_path, "internal/mail/mail.go", "package mail\n")
    _write(
        tmp_path,
        "cmd/digest/main.go",
        "package main\n\n"
        'import "fmt"\n'
        "import (\n"
        '\t"net/http"\n'
        '\tcron "github.com/robfig/cron/v3"\n'
        '\t_ "github.com/lib/pq"\n'
        '\t. "github.com/hibiken/asynq"\n'
        '\t"example.com/acme/internal/mail"\n'
        ")\n"
        '// import "github.com/go-co-op/gocron"\n'
        'var s = "github.com/riverqueue/river"\n',
    )
    _write(tmp_path, "vendor/github.com/x/y/y.go", 'package y\nimport "github.com/z/z"\n')
    files = scan_workspace(tmp_path)
    f = files["cmd/digest/main.go"]
    assert f.ecosystem == "go"
    assert f.packages == {
        "github.com/robfig/cron/v3",
        "github.com/lib/pq",
        "github.com/hibiken/asynq",
    }
    assert f.relative == {"internal/mail/mail.go"}
    assert not any(k.startswith("vendor/") for k in files)


# --- matching picks per ecosystem --------------------------------------------------------


def test_pick_matches_python_module_and_go_module_prefix(tmp_path: Path) -> None:
    _write(tmp_path, "a.py", "import apscheduler.triggers.cron\nimport yaml\n")
    _write(tmp_path, "go.mod", "module example.com/acme\n")
    _write(tmp_path, "b.go", 'package main\nimport "github.com/robfig/cron/v3/internal"\n')
    files = scan_workspace(tmp_path)
    py = [
        Candidate(name="APScheduler", ecosystem="pypi"),
        Candidate(name="pyyaml", ecosystem="pypi", modules=["yaml"]),
    ]
    assert pick(files, py, installed=[]) == "APScheduler"
    go = [Candidate(name="robfig-cron", ecosystem="go", packages=["github.com/robfig/cron/v3"])]
    assert pick(files, go, installed=[]) == "robfig-cron"
    # an npm candidate never matches a Python or Go import with the same name
    assert pick(files, [Candidate(name="yaml", ecosystem="npm")], installed=[]) is None
