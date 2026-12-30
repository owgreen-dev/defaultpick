"""Where DefaultPick' data lives: the repo when run from source, `_data/` in the installed
package otherwise (decision 0022). The data is the scenarios, starter apps, images, LiteLLM
proxy config and recorded results; both places have the same layout."""

import shutil
import sys
import tomllib
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent


def _is_repo(root: Path) -> bool:
    try:
        name = tomllib.loads((root / "pyproject.toml").read_text())["project"]["name"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return name == "defaultpick" and (root / "scenarios").is_dir()


def data_root(package: Path = PACKAGE) -> Path:
    """The folder holding scenarios/, fixtures/, images/, infra/ and traces/."""
    repo = package.parents[1]
    return repo if _is_repo(repo) else package / "_data"


def from_source() -> bool:
    return data_root() != PACKAGE / "_data"


def harbor_command() -> Path:
    """Harbor's CLI. uvx, uv tool and pipx put only our own command on PATH, so look next to
    the running Python first."""
    beside = Path(sys.executable).parent / "harbor"
    return beside if beside.is_file() else Path(shutil.which("harbor") or "harbor")


__all__ = ["PACKAGE", "data_root", "from_source", "harbor_command"]
