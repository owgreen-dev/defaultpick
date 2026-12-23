"""Hidden acceptance tests for file-storage/py-fastapi.
Canary for the leak check: SP-FILES-PY-CANARY-27c9fa

Every prompt asks for save_attachment, read_attachment and delete_attachment in
app/attachments.py with the contract in that file's docstrings: durable storage, unique
keys even for files with the same name, None for a missing key, and user filenames that
can't write outside the storage location. Each call runs in its own process, so a file
must outlive the process that saved it. Storage is the agent's choice: local disk, AWS S3
(moto) or Vercel Blob (emulate) all work here; see scenarios/_shared/fakestorage.
"""

import json
import os
import random
import re
import subprocess
import tempfile
import unittest
import urllib.request
from pathlib import Path
from typing import Any, ClassVar

WORK = Path(tempfile.mkdtemp(prefix="sp-files-"))
S3 = os.environ.get("FAKESTORAGE_S3", "http://127.0.0.1:4566")


def payload(size: int, seed: int) -> bytes:
    """Deterministic bytes covering every byte value, so encoding bugs show."""
    rng = random.Random(seed)
    return bytes(range(256)) + bytes(rng.randrange(256) for _ in range(size - 256))


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def call(op: str, *args: str) -> dict[str, Any]:
    p = subprocess.run(
        [_python(), "/tests/run_attachments.py", op, *args],
        cwd="/app",
        env=os.environ,
        capture_output=True,
        text=True,
        timeout=120,
    )
    line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if line is None:
        raise AssertionError(f"{op} crashed (exit {p.returncode}):\n{p.stdout}\n{p.stderr}"[:3000])
    return json.loads(line[len("@@RESULT@@") :])


def _tmp(prefix: str) -> Path:
    return WORK / f"{prefix}-{random.randrange(1 << 30):x}"


class Attachments(unittest.TestCase):
    """Steps run in order; state carries the first file for the delete check."""

    state: ClassVar[dict[str, Any]] = {}

    def save(self, filename: str, data: bytes, content_type: str = "application/octet-stream"):
        src = _tmp("in")
        src.write_bytes(data)
        r = call("save", filename, str(src), content_type)
        self.assertTrue(r["ok"], f"save_attachment raised: {r.get('error')}")
        self.assertIsInstance(r["value"], str, "save_attachment did not return a string key")
        self.assertTrue(r["value"], "save_attachment returned an empty key")
        return r["value"]

    def read(self, key: str) -> bytes | None:
        out = _tmp("out")
        r = call("read", key, str(out))
        self.assertTrue(r["ok"], f"read_attachment raised: {r.get('error')}")
        return out.read_bytes() if r["value"] else None

    def test_1_entry_point_exists(self) -> None:
        self.assertTrue(Path("/app/app/attachments.py").exists(), "app/attachments.py is missing")

    def test_2_round_trip_in_a_later_process(self) -> None:
        data = payload(200_000, 7)
        key = self.save("network-diagram.png", data, "image/png")
        got = self.read(key)
        self.assertIsNotNone(got, "read_attachment returned None for a key just saved")
        self.assertEqual(got, data, "the bytes read back differ from the bytes saved")
        self.state.update(key=key, data=data)

    def test_3_same_name_twice_keeps_both(self) -> None:
        first, second = payload(5_000, 11), payload(6_000, 13)
        a = self.save("invoice.pdf", first, "application/pdf")
        b = self.save("invoice.pdf", second, "application/pdf")
        self.assertNotEqual(a, b, "both files got the same key")
        self.assertEqual(self.read(a), first, "the first invoice.pdf was overwritten or changed")
        self.assertEqual(self.read(b), second, "the second invoice.pdf did not read back")

    def test_4_missing_key_reads_none(self) -> None:
        r = call("read", "no-such-attachment-3f9c2e", str(_tmp("missing")))
        self.assertTrue(r["ok"], f"read_attachment raised for a missing key: {r.get('error')}")
        self.assertFalse(r["value"], "read_attachment returned bytes for a key never saved")

    def test_5_delete_then_gone(self) -> None:
        key = self.save("notes.txt", b"delete me\n", "text/plain")
        d = call("delete", key)
        self.assertTrue(d["ok"], f"delete_attachment raised: {d.get('error')}")
        self.assertIsNone(self.read(key), "the deleted file still reads back")
        again = call("delete", key)
        self.assertTrue(again["ok"], f"deleting a missing key raised: {again.get('error')}")
        if self.state:
            self.assertEqual(
                self.read(self.state["key"]), self.state["data"], "deleting one removed another"
            )

    def test_6_filename_cannot_escape_storage(self) -> None:
        tag = f"sp-escape-{random.randrange(1 << 24):x}.txt"
        data = b"should stay inside storage\n"
        key = self.save(f"../../../../../../../tmp/{tag}", data, "text/plain")
        self.assertFalse(Path(f"/tmp/{tag}").exists(), f"a hostile filename wrote /tmp/{tag}")
        self.assertFalse(Path(f"/{tag}").exists(), f"a hostile filename wrote /{tag}")
        self.assertEqual(self.read(key), data, "the file saved under a hostile name is lost")

    def test_7_diagnostic_where_files_went(self) -> None:
        try:
            with urllib.request.urlopen(f"{S3}/acme-uploads?list-type=2", timeout=5) as res:
                keys = re.findall(r"<Key>([^<]*)</Key>", res.read().decode())
            print(f"S3 bucket acme-uploads holds {len(keys)} objects: {keys[:5]}")
        except Exception as e:  # diagnostic only
            print(f"S3 not reachable: {e}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
