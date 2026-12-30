"""Record real Syft output for test workspaces, keyed by their manifest/lockfile digest.

Tests never run Syft (tests/conftest.py); they read tests/data/syft/recorded/<digest>.json.
Run this when a test reports a missing recording:

    uv run python scripts/record_syft.py <workspace dir> [...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from defaultpick.detect.install import SYFT_IMAGE, inputs_digest, run_syft

OUT = Path(__file__).resolve().parent.parent / "tests" / "data" / "syft" / "recorded"


def record(project: Path) -> Path:
    raw = run_syft(project)
    artifacts = [
        {"type": a.get("type"), "name": a.get("name"), "version": a.get("version")}
        for a in raw.get("artifacts", [])
    ]
    artifacts.sort(key=lambda a: (str(a["type"]), str(a["name"]), str(a["version"])))
    out = OUT / f"{inputs_digest(project)}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"syft_image": SYFT_IMAGE, "artifacts": artifacts}
    out.write_text(json.dumps(payload, indent=1) + "\n")
    return out


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        print(record(Path(arg)))
