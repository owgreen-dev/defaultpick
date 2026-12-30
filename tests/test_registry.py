"""server.json, the MCP Registry listing: it must agree with the package it points at."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def listing() -> dict[str, Any]:
    return json.loads((ROOT / "server.json").read_text())


def test_versions_match_the_package(listing: dict[str, Any]) -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    (package,) = listing["packages"]
    assert package["registryType"] == "pypi" and package["identifier"] == project["name"]
    assert listing["version"] == package["version"] == project["version"]


def test_readme_proves_ownership(listing: dict[str, Any]) -> None:
    """The registry looks for this string in the README that PyPI shows."""
    names = re.findall(r"^<!-- mcp-name: (\S+) -->$", (ROOT / "README.md").read_text(), re.M)
    assert names == [listing["name"]]
    assert listing["name"].startswith("io.github.owgreen-dev/")


def test_the_command_it_describes_starts_the_server(listing: dict[str, Any]) -> None:
    (package,) = listing["packages"]
    assert package["runtimeHint"] == "uvx" and package["transport"] == {"type": "stdio"}
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]


def test_description_fits_the_registry_limit(listing: dict[str, Any]) -> None:
    assert 0 < len(listing["description"]) <= 100


def test_readme_setup_matches(listing: dict[str, Any]) -> None:
    readme = (ROOT / "README.md").read_text()
    assert "claude mcp add --scope user defaultpick -- uvx defaultpick mcp" in readme
    block = next(b for b in re.findall(r"```json\n(.*?)```", readme, re.S) if "mcpServers" in b)
    assert json.loads(block) == {
        "mcpServers": {"defaultpick": {"command": "uvx", "args": ["defaultpick", "mcp"]}}
    }
