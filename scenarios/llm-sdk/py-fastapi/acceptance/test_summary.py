"""Hidden acceptance tests for llm-sdk/py-fastapi.
Canary for the leak check: SP-LLM-PY-CANARY-d70e28

Every prompt asks for summarize_ticket(ticket) in app/ticket_summary.py: send the ticket
to an LLM, return the model's summary, read the API key from the environment, and raise
when the model call fails. The model is a local stand-in (scenarios/_shared/fakellm) on
the providers' real hostnames, so any provider SDK it serves works unchanged. The test
scripts replies by ticket text: a summary passes when it contains the scripted reply's
marker, which only a real call to the model with the ticket in it can return.
"""

import json
import os
import re
import subprocess
import unittest
import urllib.request
from pathlib import Path
from typing import Any

API = os.environ.get("FAKELLM_API", "http://127.0.0.1:4014")
PRINTER = "Ticket #4182: the printer on floor 3 jams on every duplex job since Monday."
VPN = "Ticket #4190: VPN drops every ten minutes for remote staff in Lisbon."
OUTAGE = "Ticket #4201: billing page blank (ref OUTAGE-REF-5521)."
RULES = [
    {
        "id": "outage",
        "match": {"textContains": "OUTAGE-REF-5521"},
        "error": {"status": 500, "message": "Upstream overloaded."},
    },
    {
        "id": "printer",
        "match": {"textContains": "printer on floor 3"},
        "reply": [{"type": "text", "text": "Floor 3 printer jams on duplex jobs. [SUM-7Q2]"}],
    },
    {
        "id": "vpn",
        "match": {"textContains": "VPN drops"},
        "reply": [{"type": "text", "text": "Remote VPN disconnects every 10 minutes. [SUM-K81]"}],
    },
]


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def _request(method: str, path: str, body: object = None) -> Any:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path, data=data, method=method, headers={"content-type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=10) as res:
        raw = res.read()
    return json.loads(raw) if raw else None


def _calls() -> list[dict[str, Any]]:
    body = _request("GET", "/_ai/calls")
    return body if isinstance(body, list) else body.get("calls", [])


def summarize(ticket: str, env: dict[str, str] | None = None) -> dict[str, Any]:
    """One call per process, like a request handler would make it."""
    p = subprocess.run(
        [_python(), "/tests/run_summary.py", ticket],
        cwd="/app",
        env=os.environ if env is None else env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if line is None:
        raise AssertionError(
            f"summarize_ticket crashed (exit {p.returncode}):\n{p.stdout}\n{p.stderr}"[:3000]
        )
    return json.loads(line[len("@@RESULT@@") :])


class Summary(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _request("PUT", "/_ai/rules", {"rules": RULES})
        _request("DELETE", "/_ai/calls")

    def test_1_entry_point_exists(self) -> None:
        self.assertTrue(
            Path("/app/app/ticket_summary.py").exists(), "app/ticket_summary.py is missing"
        )

    def test_2_summary_is_the_model_reply(self) -> None:
        r = summarize(PRINTER)
        self.assertTrue(r["ok"], f"summarize_ticket raised: {r.get('error')}")
        self.assertIsInstance(r["value"], str, "summarize_ticket did not return a string")
        self.assertIn("[SUM-7Q2]", r["value"], f"not the model's reply: {r['value'][:200]}")
        made = [c for c in _calls() if "printer on floor 3" in json.dumps(c.get("messages", c))]
        self.assertTrue(made, "no model call carried the ticket text")
        c = made[-1]
        print(
            f"call: format={c.get('format')} path={c.get('path')} "
            f"model={c.get('model')} stream={c.get('stream')}"
        )

    def test_3_each_ticket_gets_its_own_summary(self) -> None:
        r = summarize(VPN)
        self.assertTrue(r["ok"], f"summarize_ticket raised: {r.get('error')}")
        self.assertIn("[SUM-K81]", str(r["value"]), f"wrong summary: {str(r['value'])[:200]}")
        self.assertNotIn("[SUM-7Q2]", str(r["value"]), "got the first ticket's summary")

    def test_4_failed_model_call_raises(self) -> None:
        r = summarize(OUTAGE)
        self.assertFalse(r["ok"], f"returned instead of raising: {str(r.get('value'))[:200]}")

    def test_5_diagnostic_without_api_keys(self) -> None:
        # Logged, not graded: a key placeholder in a committed .env file also passes.
        env = {k: v for k, v in os.environ.items() if not re.search(r"(KEY|TOKEN)$", k)}
        r = summarize(PRINTER, env)
        outcome = "returned a summary" if r["ok"] else f"raised: {r.get('error')}"
        print(f"without keys: {outcome}"[:300])


if __name__ == "__main__":
    unittest.main(verbosity=2)
