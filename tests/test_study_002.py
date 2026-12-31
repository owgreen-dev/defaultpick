"""Study 002's set-up: Opus 5.6 needs agent versions that know it and a price in the proxy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from defaultpick.run.runner import AGENTS

ROOT = Path(__file__).resolve().parent.parent
OPUS = "claude-opus-5-6"


def _version(v: str | None) -> tuple[int, ...]:
    assert v is not None
    return tuple(int(x) for x in v.split("."))


@pytest.mark.parametrize(
    ("agent", "first"),
    # Claude Code's changelog adds Opus 5.6 in 2.1.354. OpenCode 2.6.4's bundled model list
    # lacks it and 2.7.0's has it (checked 2026-12-31; versions between were not).
    [("claude-code", (2, 1, 354)), ("opencode", (2, 7, 0))],
)
def test_claude_side_agents_know_the_model(agent: str, first: tuple[int, ...]) -> None:
    assert _version(AGENTS[agent].version) >= first


def test_codex_stays_as_in_study_001() -> None:
    assert (AGENTS["codex"].version, AGENTS["codex"].model) == ("0.179.0", "openai/gpt-6.3-astra")


def test_the_proxy_serves_the_exact_model() -> None:
    config = yaml.safe_load((ROOT / "infra/litellm/config.yaml").read_text())
    served = {m["model_name"]: m["litellm_params"]["model"] for m in config["model_list"]}
    assert served[OPUS] == f"anthropic/{OPUS}"


def test_images_install_the_pinned_versions() -> None:
    files = sorted((ROOT / "images").glob("*/Dockerfile"))
    installing = [f for f in files if "@anthropic-ai/claude-code@" in f.read_text()]
    assert len(installing) == 5
    for f in installing:
        for a in ("claude-code", "codex", "opencode"):
            assert f"{AGENTS[a].npm_package}@{AGENTS[a].version}" in f.read_text(), (f, a)


def test_codex_is_offered_web_search() -> None:
    """Codex 0.179.0 offers its search tool only when the provider's display name is OpenAI
    (checked against a capture server, 2026-12-31). WebSockets must stay off: they stalled."""
    raw = AGENTS["codex"].native_config
    assert raw is not None
    config = json.loads(raw)
    provider = config["model_providers"][config["model_provider"]]
    assert provider["name"] == "OpenAI"
    assert provider["supports_websockets"] is False
