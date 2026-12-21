"""Cost governor: a local LiteLLM proxy with one budget-capped virtual key per run.

Real vendor keys go only into the proxy container's environment (passed to
`docker compose up` explicitly); agents only ever get a virtual key. The master key and
database password are random per run and live only in this process.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from types import TracebackType
from typing import Any, cast

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE_FILE = REPO_ROOT / "infra" / "litellm" / "compose.yaml"
VENDOR_KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY")
HOST_URL = "http://127.0.0.1:4000"
CONTAINER_URL = "http://host.docker.internal:4000"


class Proxy:
    """Context manager: `docker compose up` on enter, `down -v` (by project name) on exit."""

    base_url = CONTAINER_URL

    def __init__(
        self,
        project: str,
        env: Mapping[str, str] | None = None,
        compose_file: Path = COMPOSE_FILE,
    ) -> None:
        self.project = project
        self._compose_file = compose_file
        source = os.environ if env is None else env
        self._vendor = {k: source[k] for k in VENDOR_KEYS if source.get(k)}
        self._master = "sk-" + secrets.token_hex(24)
        self._db_password = secrets.token_hex(16)

    def _compose_env(self) -> dict[str, str]:
        keep = ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", "TMPDIR")
        env = {k: os.environ[k] for k in keep if k in os.environ}
        env.update(self._vendor)
        env["LITELLM_MASTER_KEY"] = self._master
        env["LITELLM_DB_PASSWORD"] = self._db_password
        return env

    def __enter__(self) -> Proxy:
        cmd = ["docker", "compose", "-f", str(self._compose_file), "-p", self.project]
        subprocess.run(
            [*cmd, "up", "-d", "--wait"],
            env=self._compose_env(),
            check=True,
            capture_output=True,
            timeout=600,
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        # By project name, without -f: the compose file is not needed to tear down.
        subprocess.run(
            ["docker", "compose", "-p", self.project, "down", "-v", "--remove-orphans"],
            check=False,
            capture_output=True,
            timeout=300,
        )

    def _request(self, path: str, bearer: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(HOST_URL + path, data=data, method="POST" if data else "GET")
        req.add_header("Authorization", f"Bearer {bearer}")  # keys in headers, never URLs
        if data:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())

    def mint_key(self, alias: str, max_budget: float) -> str:
        out = self._request(
            "/key/generate", self._master, {"key_alias": alias, "max_budget": max_budget}
        )
        return str(cast(dict[str, Any], out)["key"])

    def key_spend(self, key: str) -> float:
        out = cast(dict[str, Any], self._request("/key/info", key))
        info = cast(dict[str, Any], out.get("info") or {})
        return float(info.get("spend") or 0.0)


def settled_spend(proxy: Any, key: str, wait_s: float = 3.0, tries: int = 10) -> float:
    """Read key spend until two reads agree (LiteLLM writes spend in batches)."""
    last = proxy.key_spend(key)
    for _ in range(tries):
        time.sleep(wait_s)
        cur = proxy.key_spend(key)
        if cur == last:
            return cur
        last = cur
    return last


__all__ = ["CONTAINER_URL", "VENDOR_KEYS", "Proxy", "settled_spend"]
