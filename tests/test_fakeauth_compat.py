"""Runs the Node tests of the fakeauth compat proxy (scenarios/_shared/fakeauth/compat.mjs)."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "scenarios" / "_shared" / "fakeauth" / "compat.test.mjs"


def test_compat_proxy_node_tests_pass() -> None:
    node = shutil.which("node")
    assert node, "node is needed to test the fakeauth compat proxy"
    p = subprocess.run([node, "--test", str(TESTS)], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout[-4000:] + p.stderr[-2000:]
