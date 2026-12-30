import importlib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from defaultpick import __version__
from defaultpick.cli import app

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
    assert importlib.import_module(f"defaultpick.{name}").__doc__


def test_cli_version() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_cli_export_without_arguments_is_a_usage_error() -> None:
    # Until M8 this checked the export stub ("arrives in M8"); M8 built export, and no
    # stubs are left. Missing arguments still exit 2 with usage help.
    result = CliRunner().invoke(app, ["export"])
    assert result.exit_code == 2
    assert "export [OPTIONS] {run}" in result.output and "Missing" in result.output


@pytest.mark.parametrize("cmd", [["run", "--dry-run"], ["plan"], ["run", "--agents", "oracle"]])
def test_a_folder_that_is_not_a_scenario_is_a_clean_error(cmd: list[str], tmp_path: Path) -> None:
    # Found in M8: `defaultpick run scenarios/*/* --dry-run` also matches scenarios/_shared/...
    # and crashed with a traceback.
    (tmp_path / "not-a-scenario").mkdir()
    result = CliRunner().invoke(app, [cmd[0], str(tmp_path / "not-a-scenario"), *cmd[1:]])
    assert result.exit_code == 2, result.output
    assert "scenario.yaml" in result.output
    assert "Traceback" not in result.output
