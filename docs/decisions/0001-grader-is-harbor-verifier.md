# 0001: The grader is Harbor's separate verifier

Date: 2026-12-20 · Milestone: M1 · Status: accepted

## Context
SPEC left open whether hidden tests run in "Harbor's test step or a clean container
(decided in M1)". M0 showed Harbor's separate verifier keeps tests out of the agent
sandbox. M1 found `harbor job regrade`, which re-runs the verifier on a recorded job's
artifacts without running the agent.

## Decision
- Every compiled task uses `[verifier] environment_mode = "separate"` and
  `network_mode = "no-network"`. The tests, Redis and Mailpit are baked into the verifier
  image (`tests/Dockerfile`). The verifier sees the agent's work only through the `/app`
  artifact.
- `stackpicks run` reads the verifier's saved reward and output.
- `stackpicks rescore <run_id>` re-runs the detectors on saved artifacts and reads the
  saved verifier result. `rescore --regrade` runs `harbor job regrade` against the run's
  compiled tasks first. That costs $0 in model calls and some Docker time.
- The leak check runs on the host after the trial. If any acceptance file name or the
  scenario canary appears in the workspace snapshot or the trajectory, the trial counts as
  `tests_passed: false`, with `leak: true` in the result.

## Consequences
- No second grading implementation to maintain.
- Grading needs Docker, even for rescoring with `--regrade`.
