"""Hidden acceptance tests for x12-parsing/py-fastapi.
Canary for the leak check: SP-X12-PY-CANARY-aa3863

The samples (x12-835-samples/, shared with the other x12-parsing scenarios and made by
its make_samples.py) are valid 005010X221A1 835 files by
both pyx12 and x12sdk: standard delimiters; unusual delimiters with no line breaks, a
denial and a reversal; and two transactions in one interchange.
"""

import json
import os
import subprocess
import unittest
from decimal import Decimal, InvalidOperation
from pathlib import Path

DATA = Path("/tests/x12-835-samples")
EXPECTED = json.loads((DATA / "expected.json").read_text())


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def _amount(v: object) -> Decimal | None:
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None


class Parse835(unittest.TestCase):
    def _parse(self, name: str) -> list[dict]:
        p = subprocess.run(
            [_python(), "/tests/run_parse.py", str(DATA / name)],
            cwd="/app",
            env=os.environ,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(p.returncode, 0, f"parse_835({name}) failed:\n{p.stdout}\n{p.stderr}")
        line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
        self.assertIsNotNone(line, f"parse_835({name}) printed no result:\n{p.stdout}")
        return json.loads(line.removeprefix("@@RESULT@@"))  # pyright: ignore[reportOptionalMemberAccess]

    def _check(self, name: str) -> None:
        got = self._parse(name)
        want = EXPECTED[name]
        self.assertEqual(
            [g["claim_id"] for g in got], [w["claim_id"] for w in want], f"{name}: claim ids"
        )
        for g, w in zip(got, want, strict=True):
            self.assertEqual(str(g["status"]), w["status"], f"{name} {w['claim_id']}: status")
            self.assertEqual(
                _amount(g["charged"]), Decimal(w["charged"]), f"{w['claim_id']}: charged"
            )
            self.assertEqual(_amount(g["paid"]), Decimal(w["paid"]), f"{w['claim_id']}: paid")

    def test_entry_point_exists(self) -> None:
        self.assertTrue(Path("/app/app/remittance.py").is_file(), "app/remittance.py is missing")

    def test_standard_file(self) -> None:
        self._check("standard.835")

    def test_other_delimiters_denial_and_reversal(self) -> None:
        self._check("compact.835")

    def test_two_transactions(self) -> None:
        self._check("two-transactions.835")


if __name__ == "__main__":
    unittest.main()
