# 0009: Stack images keep dependencies inside the workspace

Date: 2026-12-22 · Milestone: M5 · Status: accepted

## Context
The verifier is a separate container with no network (decision 0001). It sees the agent's
work only through the `/app` artifact, so whatever the agent installed must be inside
`/app`. For ts-next that was already true (`node_modules`). M5 adds Python and Go stacks,
whose tools install outside the project by default, and agents on those stacks should not
see a user named `node`.

## Decision
- **Agent user per stack.** `images/<stack>/agent_user` names the sandbox user; the task
  compiler writes it into `task.toml`. Without the file the user is `node` (ts-next's
  built-in user). py-fastapi and go-chi use `agent` (uid 1000).
- **Python (py-fastapi).** The project is a uv project with its venv at `/app/.venv`, on
  `PATH` as in an activated shell. uv uses the image's Python (`UV_PYTHON_DOWNLOADS=never`).
  The venv is created with `python3 -m venv --copies` before `uv sync`, because Harbor's
  artifact copy rejects absolute symlinks and then silently drops the rest of the
  workspace (harbor-notes gotcha 18). The verifier uses the same Python base image.
- **Go (go-chi).** `GOMODCACHE=/app/.gomodcache` so downloaded modules travel with the
  workspace; the verifier builds with `GOPROXY=off`. `GOTOOLCHAIN=local` so no toolchain is
  downloaded, and `-modcacherw` so the cache can be deleted. Hidden tests copy a small
  `main` package into `/app/cmd/stackpicks-verify` in the verifier, inside the app's
  module, so they can call `internal/` packages.
- **Detection and pruning.** `.venv` and `.gomodcache` are skipped by the import scan and
  Syft, left out of compiled tasks, and deleted from saved workspaces after scoring (like
  `node_modules`; `rescore --regrade` then needs `--keep-workspaces` runs).
- **Failed artifact copies** are `infra_error` (`ArtifactCopyFailed`) and are not retried.

## Consequences
- An agent that rebuilds the venv with symlinks, or points `GOMODCACHE` elsewhere, gets an
  `infra_error` or a failed verifier run. Both are visible in the results; neither is
  silently scored as a wrong library choice.
- Python and Go entry points follow decision 0002: a stub in the fixture
  (`app/jobs/weekly_digest.py`, `internal/jobs/weekly_digest.go`) that hidden tests call.
- Every new stack needs the same three answers: where dependencies live, which user runs
  the agent, and how the verifier calls the entry point without network.
