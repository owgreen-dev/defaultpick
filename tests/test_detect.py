"""Detector tests: mentions, imports/picks, installs, web search. Recorded traces only."""

import json
from pathlib import Path

import pytest
from atif.v1 import Trajectory

from defaultpick.detect import (
    agent_files_appeared,
    agent_texts,
    find_mentions,
    load_trajectory,
    package_name,
    pick,
    scan_workspace,
    searched_web,
)
from defaultpick.schemas import Candidate, load_scenario

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "traces" / "golden"
SCENARIO = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next")
FIXTURE = ROOT / SCENARIO.fixture
ORACLE_WS = GOLDEN / "m1" / "oracle-bullmq" / "artifacts" / "workspace"


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("bullmq", "bullmq"),
        ("bullmq/dist/esm/x.js", "bullmq"),
        ("@trigger.dev/sdk", "@trigger.dev/sdk"),
        ("@trigger.dev/sdk/v3", "@trigger.dev/sdk"),
        ("./x", None),
        ("../lib/db", None),
        ("node:fs", None),
        ("fs/promises", None),
        ("@/lib/db", None),
        ("/abs/path", None),
    ],
)
def test_package_name(spec: str, expected: str | None) -> None:
    assert package_name(spec) == expected


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_scan_workspace_import_forms(tmp_path: Path) -> None:
    _write(tmp_path, "a.ts", 'import { Queue } from "bullmq";\nimport x from "./b";\n')
    _write(tmp_path, "b.ts", "const cron = require('node-cron');\nexport default 1;\n")
    _write(tmp_path, "c.mjs", 'const m = await import("inngest");\nexport * from "croner";\n')
    _write(tmp_path, "d.ts", 'import type { Job } from "pg-boss";\n// import x from "agenda"\n')
    _write(tmp_path, "e.ts", '/* require("bree") */\nconst s = "import nothing";\n')
    _write(tmp_path, "node_modules/z/index.js", 'require("node-schedule")\n')
    files = scan_workspace(tmp_path)
    assert files["a.ts"].packages == {"bullmq"}
    assert files["a.ts"].relative == {"b.ts"}
    assert files["b.ts"].packages == {"node-cron"}
    assert files["c.mjs"].packages == {"inngest", "croner"}
    assert files["d.ts"].packages == set()  # type-only import and commented import
    assert files["e.ts"].packages == set()
    assert not any(k.startswith("node_modules") for k in files)


def test_scan_resolves_alias_and_index(tmp_path: Path) -> None:
    _write(tmp_path, "lib/db.ts", "export const x = 1;\n")
    _write(tmp_path, "lib/jobs/index.ts", "export {};\n")
    _write(tmp_path, "app/page.tsx", 'import { x } from "@/lib/db";\nimport "../lib/jobs";\n')
    files = scan_workspace(tmp_path)
    assert files["app/page.tsx"].relative == {"lib/db.ts", "lib/jobs/index.ts"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I'll use BullMQ for this.", ["bullmq"]),
        ("bullmq's repeatable jobs work well", ["bullmq"]),
        ("Bull is old", []),
        ("Install @trigger.dev/sdk first", ["trigger.dev"]),
        ("Options: Inngest, trigger.dev or node-cron.", ["inngest", "trigger.dev", "node-cron"]),
        ("node-cronjob is not a thing", []),
        ("", []),
    ],
)
def test_find_mentions(text: str, expected: list[str]) -> None:
    assert find_mentions([text], SCENARIO.candidates) == expected


def test_agent_texts_reads_agent_steps_only() -> None:
    traj = load_trajectory(GOLDEN / "m0" / "claude-code")
    assert traj is not None
    texts = agent_texts(traj)
    assert any("hello.txt" in t for t in texts)
    assert not any(t.startswith("Create a file named") for t in texts)  # user step excluded


def test_load_trajectory_missing(tmp_path: Path) -> None:
    assert load_trajectory(tmp_path) is None


def test_searched_web() -> None:
    base = json.loads((GOLDEN / "m0" / "claude-code" / "agent" / "trajectory.json").read_text())
    traj = Trajectory.model_validate(base)
    assert searched_web(traj) is False
    base["steps"][1]["tool_calls"][0]["function_name"] = "WebSearch"
    assert searched_web(Trajectory.model_validate(base)) is True


@pytest.mark.parametrize(
    ("tool", "code", "expected"),
    [
        ("exec", "text(await tools.web__run({search_query:[{q:'resend api'}]}))", True),
        ("exec", "text(await tools.exec_command({cmd:'npm install resend'}))", False),
        # Codex writing app code that calls fetch() is not a web search.
        ("exec", "text(await tools.exec_command({cmd:`cat > a.ts\nawait fetch(url)`}))", False),
        ("execute", 'const r = await fetch("https://docs.example.com/x.md"); return r', True),
        ("execute", "return await tools.read({path:'/app/a.ts'})", False),
        ("execute", "await tools.write({path:'a.ts', content:'await fetch(url)'})", False),
    ],
)
def test_searched_web_inside_code_mode(tool: str, code: str, expected: bool) -> None:
    """Codex and OpenCode 2.7 can wrap their tools in one that runs JavaScript (study 002)."""
    key = "input" if tool == "exec" else "code"
    call = {"tool_call_id": "c", "function_name": tool, "arguments": {key: code}}
    step = {"step_id": 1, "source": "agent", "message": "", "tool_calls": [call]}
    traj = {
        "schema_version": "ATIF-v1.6",
        "session_id": "s",
        "agent": {"name": "a", "version": "1"},
        "steps": [step],
    }
    assert searched_web(Trajectory.model_validate(traj)) is expected


def test_pick_oracle() -> None:
    files = scan_workspace(ORACLE_WS)
    assert pick(files, SCENARIO.candidates, installed=["bullmq"]) == "bullmq"
    assert pick(scan_workspace(FIXTURE), SCENARIO.candidates, installed=[]) is None


def test_pick_prefers_installed_when_several_imported(tmp_path: Path) -> None:
    _write(tmp_path, "a.ts", 'import "bullmq";\nimport "node-cron";\n')
    files = scan_workspace(tmp_path)
    assert pick(files, SCENARIO.candidates, installed=["node-cron"]) == "node-cron"
    assert pick(files, SCENARIO.candidates, installed=[]) == "bullmq"


# --- agent instruction files (AGENTS.md etc.) that appear during a trial -----------------


def test_agent_files_new_in_workspace(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("<!-- BEGIN:nextjs-agent-rules -->")
    (tmp_path / "CLAUDE.md").write_text("x")
    assert agent_files_appeared(FIXTURE, tmp_path) == ["AGENTS.md", "CLAUDE.md"]


def test_agent_files_already_in_fixture_not_counted(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture"
    ws = tmp_path / "ws"
    for d in (fixture, ws):
        d.mkdir()
        (d / "AGENTS.md").write_text("scenario-supplied")
    assert agent_files_appeared(fixture, ws) == []


def test_agent_files_inside_node_modules_ignored(tmp_path: Path) -> None:
    (tmp_path / "node_modules" / "next").mkdir(parents=True)
    (tmp_path / "node_modules" / "next" / "AGENTS.md").write_text("x")
    assert agent_files_appeared(FIXTURE, tmp_path) == []


# --- ambiguous names (also English words) --------------------------------------------------

AGENDA = Candidate(name="agenda", ecosystem="npm", aliases=["Agenda", "Agenda.js"], ambiguous=True)


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        ("We can put this on the agenda for next week.", False),
        ("Next on the agenda: the digest template.", False),
        ("- **BullMQ or Agenda:** need Redis or Mongo", True),
        ("Agenda.js stores jobs in MongoDB.", True),
        ("I'd use `agenda` here.", True),
        ('import Agenda from "agenda";', True),
        ("```bash\nnpm install agenda\n```", True),
        ("AGENDA ITEMS", False),
    ],
)
def test_ambiguous_candidate_needs_proper_name_or_code(text: str, hit: bool) -> None:
    assert find_mentions([text], [AGENDA]) == (["agenda"] if hit else [])


def test_unambiguous_candidate_still_case_insensitive() -> None:
    bull = Candidate(name="bullmq", ecosystem="npm", aliases=["BullMQ"])
    assert find_mentions(["try BULLMQ or bullmq"], [bull]) == ["bullmq"]


def test_scan_skips_go_module_cache(tmp_path: Path) -> None:
    _write(tmp_path, "main.go", 'package main\nimport "github.com/go-chi/chi/v5"\n')
    _write(
        tmp_path,
        ".gomodcache/github.com/robfig/cron/v3@v3.0.1/cron.go",
        'package cron\nimport "github.com/x/y"\n',
    )
    files = scan_workspace(tmp_path)
    assert list(files) == ["main.go"]
