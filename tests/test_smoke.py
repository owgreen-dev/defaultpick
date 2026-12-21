import importlib

import pytest
from typer.testing import CliRunner

from stackpicks import __version__
from stackpicks.cli import app

MODULES = [
    "schemas",
    "plan",
    "scenarios",
    "run",
    "budget",
    "detect",
    "grade",
    "stats",
    "report",
    "mcp",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    assert importlib.import_module(f"stackpicks.{name}").__doc__


def test_cli_version() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_cli_stub_exits_nonzero() -> None:
    # compare arrives in M6; stubs exit 2 with a pointer to the spec
    result = CliRunner().invoke(app, ["compare"])
    assert result.exit_code == 2
    assert "M6" in result.output
