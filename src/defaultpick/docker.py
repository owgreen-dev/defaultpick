"""Is Docker usable? Asked before any command that starts containers.

Without this, Harbor fails inside each trial and the runner takes it for an infra error:
three attempts per trial, then a finished run with no results.
"""

from __future__ import annotations

import subprocess


def docker_problem(timeout_s: float = 20) -> str | None:
    """Why containers can't start, in words for the user; None if Docker answers."""
    try:
        # The server's version, so a client without a daemon doesn't count.
        r = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except FileNotFoundError:
        return (
            "Docker is not installed, or `docker` is not on PATH. DefaultPick runs every trial "
            "in a container: https://docs.docker.com/get-started/get-docker/"
        )
    except subprocess.TimeoutExpired:
        return f"Docker is not responding (no answer in {timeout_s:g} s). Restart it and try again."
    except OSError as e:
        return f"Docker could not be started: {e}"
    if r.returncode == 0 and r.stdout.strip():
        return None
    if "permission denied" in r.stderr.lower():
        return (
            "No permission to use Docker. On Linux, add your user to the `docker` group: "
            "https://docs.docker.com/engine/install/linux-postinstall/"
        )
    detail = r.stderr.strip().splitlines()
    return "Docker isn't running. Start it and try again." + (
        f"\n  docker says: {detail[-1][:300]}" if detail else ""
    )


__all__ = ["docker_problem"]
