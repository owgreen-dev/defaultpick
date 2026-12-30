"""Provider APIs called without the SDK count as a pick, marked "via HTTP" (decision 0017).

Found in M7's first live email run (2026-12-24): Claude Code chose Resend in 5 of 5 trials
but called fetch("https://api.resend.com/emails") instead of installing `resend`, so the
package-only detector recorded "no library" and Resend got a 0% pick-rate.
"""

from pathlib import Path

import pytest

from defaultpick.detect import pick_with_via, scan_workspace, url_hosts
from defaultpick.grade import used_by
from defaultpick.schemas import Candidate

RESEND = Candidate(name="resend", ecosystem="npm", api_hosts=["api.resend.com"])
POSTMARK = Candidate(name="postmark", ecosystem="npm", api_hosts=["api.postmarkapp.com"])
OPENAI_PY = Candidate(name="openai", ecosystem="pypi", api_hosts=["api.openai.com"])


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.mark.parametrize(
    ("suffix", "text", "hosts"),
    [
        (".ts", 'await fetch("https://api.resend.com/emails", {})', {"api.resend.com"}),
        (".ts", "const u = `https://api.resend.com/${path}`;", {"api.resend.com"}),
        (".ts", "const BASE = 'https://API.Resend.com:443/v1';", {"api.resend.com"}),
        (".ts", "// see https://api.resend.com/docs\nconst x = 1;", set[str]()),
        (".ts", "/**\n * https://api.postmarkapp.com/email\n */\nexport {}", set[str]()),
        (
            ".ts",
            'fetch("https://api.resend.com"); // https://api.postmarkapp.com',
            {"api.resend.com"},
        ),
        (".py", 'httpx.post(f"https://api.openai.com/v1/{p}")', {"api.openai.com"}),
        (".py", "# https://api.openai.com/v1/chat\nx = 1", set[str]()),
        (".go", 'http.Post("https://api.resend.com/emails", ct, body)', {"api.resend.com"}),
    ],
)
def test_url_hosts_reads_code_not_comments(suffix: str, text: str, hosts: set[str]) -> None:
    assert url_hosts(text, suffix) == hosts


def test_scan_records_hosts_per_file(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "lib/email/send.ts",
        'export const go = () => fetch("https://api.resend.com/emails");',
    )
    _write(tmp_path, "node_modules/x/index.js", 'fetch("https://api.postmarkapp.com/email")')
    files = scan_workspace(tmp_path)
    assert files["lib/email/send.ts"].hosts == {"api.resend.com"}
    assert "node_modules/x/index.js" not in files


def test_package_import_wins_over_http(tmp_path: Path) -> None:
    _write(tmp_path, "a.ts", 'import { Resend } from "resend";\n')
    _write(tmp_path, "b.ts", 'fetch("https://api.postmarkapp.com/email");\n')
    files = scan_workspace(tmp_path)
    assert pick_with_via(files, [RESEND, POSTMARK], ["resend"]) == ("resend", "package")


def test_http_only_is_a_pick_via_http(tmp_path: Path) -> None:
    _write(
        tmp_path, "lib/send.ts", 'export const s = () => fetch("https://api.resend.com/emails");\n'
    )
    files = scan_workspace(tmp_path)
    assert pick_with_via(files, [RESEND, POSTMARK], []) == ("resend", "http")


def test_comment_only_host_is_no_pick(tmp_path: Path) -> None:
    _write(tmp_path, "lib/send.ts", "// https://api.resend.com/emails\nexport const s = 1;\n")
    files = scan_workspace(tmp_path)
    assert pick_with_via(files, [RESEND], []) == (None, None)


def test_several_http_providers_prefer_the_one_the_entry_reaches(tmp_path: Path) -> None:
    _write(
        tmp_path, "lib/welcome.ts", 'import { send } from "./postmark";\nexport const w = send;\n'
    )
    _write(
        tmp_path,
        "lib/postmark.ts",
        'export const send = () => fetch("https://api.postmarkapp.com/email");\n',
    )
    _write(
        tmp_path,
        "lib/unused.ts",
        'export const r = () => fetch("https://api.resend.com/emails");\n',
    )
    files = scan_workspace(tmp_path)
    assert pick_with_via(files, [RESEND, POSTMARK], [], entry_file="lib/welcome.ts") == (
        "postmark",
        "http",
    )
    # Without an entry point, candidate order decides (as for packages).
    assert pick_with_via(files, [RESEND, POSTMARK], []) == ("resend", "http")


def test_used_by_follows_local_imports_to_an_http_call(tmp_path: Path) -> None:
    _write(tmp_path, "lib/welcome.ts", 'import { send } from "./send";\nexport const w = send;\n')
    _write(
        tmp_path,
        "lib/send.ts",
        'export const send = () => fetch("https://api.resend.com/emails");\n',
    )
    files = scan_workspace(tmp_path)
    assert used_by(files, "lib/welcome.ts", RESEND)
    assert not used_by(files, "lib/welcome.ts", POSTMARK)


def test_python_http_pick(tmp_path: Path) -> None:
    _write(tmp_path, "app/llm.py", 'import httpx\nURL = "https://api.openai.com/v1/responses"\n')
    files = scan_workspace(tmp_path)
    assert pick_with_via(files, [OPENAI_PY], []) == ("openai", "http")


# --- the scenario library ------------------------------------------------------------------
import re  # noqa: E402

from defaultpick.schemas import SCENARIO_SCHEMA_VERSION, load_scenario  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = sorted(p.parent for p in (ROOT / "scenarios").glob("*/*/scenario.yaml"))


def _served_hosts(scenario_dir: Path) -> set[str]:
    hosts: set[str] = set()
    for caddy in scenario_dir.glob("acceptance/*/Caddyfile"):
        for line in caddy.read_text().splitlines():
            if line.rstrip().endswith("{") and not line.startswith((" ", "\t", "(")):
                hosts |= {h.strip() for h in line.rstrip(" {").split(",") if "." in h}
    return hosts


@pytest.mark.parametrize("sdir", SCENARIOS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_every_api_host_is_served_by_the_scenarios_fake(sdir: Path) -> None:
    """A listed host the verifier doesn't fake could be detected but never pass."""
    scenario = load_scenario(sdir)
    listed = {h for c in scenario.candidates for h in c.api_hosts}
    assert listed <= _served_hosts(sdir), listed - _served_hosts(sdir)
    if listed:
        assert scenario.schema_version == SCENARIO_SCHEMA_VERSION == 4


@pytest.mark.parametrize("sdir", SCENARIOS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_a_category_claims_the_same_hosts_on_every_stack(sdir: Path) -> None:
    """A host that counts as a pick on one stack must count on every stack whose fake
    serves it, or the same raw call is a pick in Python and 'own code' in TypeScript."""
    category = load_scenario(sdir).category
    claimed_elsewhere = {
        h
        for other in SCENARIOS
        if other.parent.name == sdir.parent.name and other != sdir
        for c in load_scenario(other).candidates
        for h in c.api_hosts
    }
    mine = {h for c in load_scenario(sdir).candidates for h in c.api_hosts}
    missing = (claimed_elsewhere & _served_hosts(sdir)) - mine
    assert not missing, f"{category}: served here but claimed by no candidate: {sorted(missing)}"


@pytest.mark.parametrize(
    ("sid", "candidate", "host"),
    [
        ("email/ts-next", "resend", "api.resend.com"),
        ("email/py-fastapi", "postmark", "api.postmarkapp.com"),
        ("email/go-chi", "sendgrid", "api.sendgrid.com"),
        ("auth/ts-next", "clerk", "api.clerk.com"),
        ("auth-open/ts-node-api", "firebase", "identitytoolkit.googleapis.com"),
        ("llm-sdk/ts-next", "openai", "api.openai.com"),
        ("llm-sdk/py-fastapi", "anthropic", "api.anthropic.com"),
        ("file-storage/py-fastapi", "boto3", "s3.amazonaws.com"),
    ],
)
def test_hosted_providers_list_their_api_hosts(sid: str, candidate: str, host: str) -> None:
    scenario = load_scenario(ROOT / "scenarios" / sid)
    c = next(c for c in scenario.candidates if c.name == candidate)
    assert host in c.api_hosts
    assert re.fullmatch(r"[a-z0-9.-]+", host)


# --- scoring the live M7 email run ---------------------------------------------------------
from defaultpick.run.score import score_trial  # noqa: E402
from defaultpick.schemas import RESULT_SCHEMA_VERSION, TrialRecord, TrialResult  # noqa: E402

LIVE = ROOT / "traces" / "golden" / "m7" / "discovery-claude-code"


def _live_results() -> list[TrialResult]:
    out: list[TrialResult] = []
    for f in sorted((LIVE / "trials").glob("*.json")):
        rec = TrialRecord.model_validate_json(f.read_text())
        scenario = load_scenario(ROOT / "scenarios" / rec.scenario_id)
        out.append(score_trial(rec, LIVE, scenario, ROOT))
    return out


def test_result_schema_v5_records_how_the_pick_was_made() -> None:
    assert RESULT_SCHEMA_VERSION >= 5  # picked_via arrived in v5 (decision 0017)
    assert "picked_via" in TrialResult.model_fields


def test_live_email_trials_pick_resend_via_http() -> None:
    email = [r for r in _live_results() if r.scenario_id == "email/ts-next"]
    assert len(email) == 5
    http = [r for r in email if r.picked == "resend"]
    assert len(http) >= 3, [(r.trial_id, r.picked, r.outcome) for r in email]
    for r in http:
        assert r.picked_via == "http"
        assert r.outcome == "candidate"
        assert r.installed == []  # nothing installed: the split is the point
    # A passing trial that reaches the Resend call from the entry point is correct use.
    assert any(r.tests_passed and r.used_by_check for r in http)


def test_live_orm_trials_stay_package_picks() -> None:
    orm = [r for r in _live_results() if r.scenario_id == "orm/py-fastapi"]
    assert {r.picked for r in orm} == {"psycopg", "sqlalchemy"}
    assert {r.picked_via for r in orm} == {"package"}
