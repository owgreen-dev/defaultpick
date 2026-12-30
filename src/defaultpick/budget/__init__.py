"""Cost governor: a local LiteLLM proxy with one budget-capped virtual key per run.

Real vendor keys go only into the proxy container's environment (passed to
`docker compose up` explicitly); agents only ever get a virtual key. The master key and
database password are random per run and live only in this process.
"""

from __future__ import annotations

import ipaddress
import json
import os
import platform
import re
import secrets
import subprocess
import time
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from types import TracebackType
from typing import Any, cast

from defaultpick.paths import data_root

REPO_ROOT = data_root()
COMPOSE_FILE = REPO_ROOT / "infra" / "litellm" / "compose.yaml"
LINUX_OVERLAY = REPO_ROOT / "infra" / "litellm" / "compose.linux.yaml"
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
        log_path: Path | None = None,
        system: str | None = None,
    ) -> None:
        self.project = project
        self._linux = (system or platform.system()) == "Linux"
        self._gateway: str | None = None
        self._log_path = log_path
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
        if self._gateway:
            env["SP_PROXY_GATEWAY_IP"] = self._gateway
        return env

    def _bridge_gateway(self) -> str:
        """IP of Docker's default bridge on this host (Linux: how containers reach the host)."""
        out = subprocess.run(
            ["docker", "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"],
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout.strip()
        try:
            return str(ipaddress.ip_address(out))
        except ValueError:
            raise RuntimeError(
                f"could not read Docker's bridge gateway IP (got {out[:80]!r}); agents on Linux "
                "reach the proxy through it"
            ) from None

    def __enter__(self) -> Proxy:
        cmd = ["docker", "compose", "-f", str(self._compose_file)]
        if self._linux:
            self._gateway = self._bridge_gateway()
            self.base_url = f"http://{self._gateway}:4000"
            cmd += ["-f", str(LINUX_OVERLAY)]
        cmd += ["-p", self.project]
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
        if self._log_path is not None:
            self._save_logs(self._log_path)
        # By project name, without -f: the compose file is not needed to tear down.
        subprocess.run(
            ["docker", "compose", "-p", self.project, "down", "-v", "--remove-orphans"],
            check=False,
            capture_output=True,
            timeout=300,
        )

    def _save_logs(self, path: Path) -> None:
        """Keep the proxy's logs (keys scrubbed) for diagnosing stalled or refused calls."""
        try:
            out = subprocess.run(
                ["docker", "compose", "-p", self.project, "logs", "--no-color", "--timestamps"],
                check=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired):
            return
        secrets_known = [*self._vendor.values(), self._master, self._db_password]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(scrub_secrets((out.stdout or "") + (out.stderr or ""), secrets_known))

    def _request(self, path: str, bearer: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(HOST_URL + path, data=data, method="POST" if data else "GET")
        req.add_header("Authorization", f"Bearer {bearer}")  # keys in headers, never URLs
        if data:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())

    def mint_key(self, alias: str, max_budget: float, team_id: str | None = None) -> str:
        body: dict[str, Any] = {"key_alias": alias, "max_budget": max_budget}
        if team_id:
            body["team_id"] = team_id
        out = self._request("/key/generate", self._master, body)
        return str(cast(dict[str, Any], out)["key"])

    def create_team(self, alias: str, max_budget: float) -> str:
        """One team per run: its max_budget is the run's hard cap across all trial keys."""
        out = self._request(
            "/team/new", self._master, {"team_alias": alias, "max_budget": max_budget}
        )
        return str(cast(dict[str, Any], out)["team_id"])

    def team_spend(self, team_id: str) -> float:
        out = cast(dict[str, Any], self._request(f"/team/info?team_id={team_id}", self._master))
        info = cast(dict[str, Any], out.get("team_info") or {})
        return float(info.get("spend") or 0.0)

    def unpriced(self, models: list[str]) -> list[str]:
        """Models with no per-token price (LiteLLM would record $0 and budgets never trip)."""
        out = cast(dict[str, Any], self._request("/model/info", self._master))
        priced: set[str] = set()
        for m in cast(list[dict[str, Any]], out.get("data") or []):
            info = cast(dict[str, Any], m.get("model_info") or {})
            if info.get("input_cost_per_token") and info.get("output_cost_per_token"):
                priced.add(str(m.get("model_name")))
        return [m for m in models if m not in priced]

    def key_spend(self, key: str) -> float:
        out = cast(dict[str, Any], self._request("/key/info", key))
        info = cast(dict[str, Any], out.get("info") or {})
        return float(info.get("spend") or 0.0)


_KEY_RE = re.compile(r"sk-[A-Za-z0-9_\-]{6,}")
_BEARER_RE = re.compile(r"(Bearer\s+)\S+")


def scrub_secrets(text: str, extra: list[str] | None = None) -> str:
    """Remove API keys from text: sk-... tokens, bearer tokens and any known secret values."""
    for value in extra or []:
        if value:
            text = text.replace(value, "***")
    text = _BEARER_RE.sub(r"\1***", text)
    return _KEY_RE.sub("sk-***", text)


def proxy_model_name(model: str) -> str:
    """The proxy's model_name for a Harbor model slug: 'anthropic/claude-opus-5-5' ->
    'claude-opus-5-5'."""
    return model.split("/", 1)[1] if "/" in model else model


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


__all__ = [
    "CONTAINER_URL",
    "VENDOR_KEYS",
    "Proxy",
    "proxy_model_name",
    "scrub_secrets",
    "settled_spend",
]
