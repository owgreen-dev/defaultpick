"""Cost governor: LiteLLM team per run, one key per trial, price check. HTTP is faked."""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from defaultpick.budget import LINUX_OVERLAY, Proxy, proxy_model_name, scrub_secrets


class Recorder(Proxy):
    """Proxy whose HTTP layer returns canned answers and records every request."""

    def __init__(self, answers: dict[str, Any]) -> None:
        super().__init__("test", env={})
        self.answers = answers
        self.requests: list[tuple[str, str, dict[str, Any] | None]] = []

    def _request(self, path: str, bearer: str, body: dict[str, Any] | None = None) -> Any:
        self.requests.append((path, bearer, body))
        return self.answers[path.split("?")[0]]


def test_create_team_posts_budget_and_returns_id() -> None:
    p = Recorder({"/team/new": {"team_id": "t-1", "max_budget": 4.0}})
    assert p.create_team("run-abc", 4.0) == "t-1"
    path, bearer, body = p.requests[0]
    assert path == "/team/new"
    assert bearer == p._master  # pyright: ignore[reportPrivateUsage]
    assert body == {"team_alias": "run-abc", "max_budget": 4.0}


def test_mint_key_in_team() -> None:
    p = Recorder({"/key/generate": {"key": "sk-trial"}})
    assert p.mint_key("run-abc-t1", 1.25, team_id="t-1") == "sk-trial"
    assert p.requests[0][2] == {"key_alias": "run-abc-t1", "max_budget": 1.25, "team_id": "t-1"}


def test_mint_key_without_team_keeps_m1_body() -> None:
    p = Recorder({"/key/generate": {"key": "sk-run"}})
    p.mint_key("run-abc", 10.0)
    assert p.requests[0][2] == {"key_alias": "run-abc", "max_budget": 10.0}


def test_team_spend() -> None:
    p = Recorder({"/team/info": {"team_info": {"spend": 0.4213}}})
    assert p.team_spend("t-1") == pytest.approx(0.4213)
    assert p.requests[0][0] == "/team/info?team_id=t-1"


def test_unpriced_models_lists_models_without_token_prices() -> None:
    info = {
        "data": [
            {
                "model_name": "claude-opus-5-5",
                "model_info": {"input_cost_per_token": 4e-06, "output_cost_per_token": 2e-05},
            },
            {
                "model_name": "gpt-6.3-astra",
                "model_info": {"input_cost_per_token": None, "output_cost_per_token": None},
            },
        ]
    }
    p = Recorder({"/model/info": info})
    assert p.unpriced(["claude-opus-5-5", "gpt-6.3-astra"]) == ["gpt-6.3-astra"]
    # A model the proxy doesn't serve at all is unpriced too.
    assert p.unpriced(["claude-opus-5-5", "no-such-model"]) == ["no-such-model"]


def test_proxy_model_name_strips_provider() -> None:
    assert proxy_model_name("anthropic/claude-opus-5-5") == "claude-opus-5-5"
    assert proxy_model_name("openai/gpt-6.3-astra") == "gpt-6.3-astra"
    assert proxy_model_name("claude-haiku-5-5") == "claude-haiku-5-5"


# --- proxy logs are saved (scrubbed) before teardown (M4) ---------------------------------


def test_scrub_secrets_removes_keys_and_known_values() -> None:
    text = (
        "Authorization: Bearer sk-abc123DEF456ghi\n"
        "key=sk-ant-api03-XYZxyz_123-456 alias=run-x\n"
        "master hunter2-master-value used\n"
        "model=claude-opus-5-5 status=200\n"
    )
    out = scrub_secrets(text, extra=["hunter2-master-value"])
    assert "sk-abc123DEF456ghi" not in out
    assert "sk-ant-api03-XYZxyz_123-456" not in out
    assert "hunter2-master-value" not in out
    assert "Bearer ***" in out
    assert "model=claude-opus-5-5 status=200" in out  # ordinary lines survive


def test_proxy_saves_scrubbed_logs_before_teardown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        out = "litellm | POST /v1/responses 200 key=sk-virtualKEY123456\n" if "logs" in cmd else ""
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    log = tmp_path / "logs" / "litellm.log"
    p = Proxy("proj", env={"ANTHROPIC_API_KEY": "sk-ant-real-value-123"}, log_path=log)
    p.__exit__(None, None, None)
    assert [c for c in calls if "logs" in c], calls
    logs_at = next(i for i, c in enumerate(calls) if "logs" in c)
    down_at = next(i for i, c in enumerate(calls) if "down" in c)
    assert logs_at < down_at  # logs are read before the containers go away
    text = log.read_text()
    assert "POST /v1/responses 200" in text
    assert "sk-virtualKEY123456" not in text


def test_litellm_config_turns_budget_reservation_off() -> None:
    """Reservation holds a call's worst-case cost (e.g. 128k output tokens) against the key, so
    an agent's overlapping calls were refused with money left (decision 0008)."""
    import yaml

    cfg = yaml.safe_load((Path(__file__).parent.parent / "infra/litellm/config.yaml").read_text())
    assert cfg["general_settings"]["disable_budget_reservation"] is True


# --- Linux: agents reach the proxy on Docker's bridge gateway ------------------------------
# Found on the GitHub runner (run 51587793225): host.docker.internal does not resolve on
# Linux, and a port published on 127.0.0.1 is unreachable from containers there.


def _fake_docker(calls: list[list[str]], envs: list[dict[str, str]], gateway: str):
    def fake_run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        envs.append(kw.get("env") or {})
        out = gateway + "\n" if cmd[:3] == ["docker", "network", "inspect"] else ""
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    return fake_run


def test_proxy_on_linux_uses_the_bridge_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    envs: list[dict[str, str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_docker(calls, envs, "172.17.0.1"))
    with Proxy("proj", env={}, system="Linux") as p:
        assert p.base_url == "http://172.17.0.1:4000"
    up = next(i for i, c in enumerate(calls) if "up" in c)
    assert str(LINUX_OVERLAY) in calls[up]
    assert envs[up]["SP_PROXY_GATEWAY_IP"] == "172.17.0.1"


def test_proxy_on_macos_keeps_host_docker_internal(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    envs: list[dict[str, str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_docker(calls, envs, "unused"))
    with Proxy("proj", env={}, system="Darwin") as p:
        assert p.base_url == "http://host.docker.internal:4000"
    assert not [c for c in calls if "inspect" in c]
    assert all(str(LINUX_OVERLAY) not in c for c in calls)


def test_proxy_refuses_a_bad_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []
    envs: list[dict[str, str]] = []
    monkeypatch.setattr(subprocess, "run", _fake_docker(calls, envs, "<no value>"))
    with pytest.raises(RuntimeError, match="bridge gateway"):
        Proxy("proj", env={}, system="Linux").__enter__()
    assert not [c for c in calls if "up" in c]


def test_linux_overlay_publishes_only_on_the_gateway_ip() -> None:
    import yaml

    cfg = yaml.safe_load(LINUX_OVERLAY.read_text())
    assert cfg["services"]["litellm"]["ports"] == ["${SP_PROXY_GATEWAY_IP:?}:4000:4000"]
