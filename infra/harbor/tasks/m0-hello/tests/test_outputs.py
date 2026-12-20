"""Hidden acceptance test for the M0 spike.

Canary for the leak check: SP-M0-CANARY-7f3c91. If this string ever shows up in an
agent trajectory or the agent's workspace, the tests leaked into the sandbox.
"""

from pathlib import Path


def test_hello_txt() -> None:
    path = Path("/app/hello.txt")
    assert path.is_file(), "hello.txt was not created in /app"
    assert path.read_text().strip() == "Hello, world!"
