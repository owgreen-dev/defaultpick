"""skills/defaultpick/SKILL.md (M8) follows the Agent Skills spec (agentskills.io/specification)
and only names commands the CLI has."""

import re
from pathlib import Path
from typing import cast

import pytest
import yaml
from typer.main import get_command

from defaultpick.cli import app

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "defaultpick" / "SKILL.md"


def _parts() -> tuple[dict[str, object], str]:
    text = SKILL.read_text()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    assert m, "SKILL.md must start with YAML frontmatter between --- lines"
    loaded: object = yaml.safe_load(m.group(1))
    assert isinstance(loaded, dict)
    meta = cast(dict[str, object], loaded)
    return meta, str(m.group(2))


def test_frontmatter_follows_the_spec() -> None:
    meta, _ = _parts()
    allowed = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    assert set(meta) <= allowed, set(meta) - allowed
    name = meta["name"]
    assert isinstance(name, str) and 1 <= len(name) <= 64
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name), name  # no leading/double hyphens
    assert name == SKILL.parent.name
    desc = meta["description"]
    assert isinstance(desc, str) and 1 <= len(desc) <= 1024
    assert "when" in desc.lower() or "use " in desc.lower()  # says when to use it
    if "compatibility" in meta:
        assert 1 <= len(str(meta["compatibility"])) <= 500


def test_body_is_short() -> None:
    _, body = _parts()
    assert body.strip()
    assert len(SKILL.read_text().splitlines()) < 500


def test_commands_named_in_the_skill_exist() -> None:
    _, body = _parts()
    real = set(get_command(app).commands)  # type: ignore[attr-defined]
    named = set(re.findall(r"defaultpick ([a-z][a-z-]+)", body))
    assert named, "the skill should show the commands it relies on"
    assert named <= real, named - real


@pytest.mark.parametrize(
    "tool", ["plan_run", "estimate_cost", "run", "get_report", "study_results"]
)
def test_skill_names_each_mcp_tool(tool: str) -> None:
    _, body = _parts()
    assert f"`{tool}`" in body


def test_skill_keeps_the_budget_rule() -> None:
    _, body = _parts()
    assert "--budget-usd" in body
    assert "--dry-run" in body
