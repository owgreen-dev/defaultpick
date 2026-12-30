"""The old name of defaultpick. The command still works and says where to go."""

import sys


def main() -> None:
    from defaultpick.cli import app

    print("stackpicks is now defaultpick: uv tool install defaultpick", file=sys.stderr)
    app()
