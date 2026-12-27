# Study 001: where work stopped (2026-12-27, session restart)

## State
- Run A (Claude Code + OpenCode): `runs/2026-12-26T14-30-43Z-eda2`, all 480 trials valid,
  $120.25. Rescored with grader 3 / schema 6 into `results.rescored.jsonl` (49 false leak
  flags fixed: 313 -> 362 passes). `results.jsonl` still holds the original scoring.
- Run B (Codex): `runs/2026-12-27T08-52-29Z-73c1`, stopped at 28 of 216 trials ($6.13)
  when the Mac ran out of memory. Its leftover containers were removed (volumes kept).
- OG's decisions (2026-12-27), all written into plan.md Deviations before any regrade:
  leak check by content (done), build paths via `entry_changed` (done), email verifier
  fix + regrade, auth "works after setup" second rate, regrade with restored deps, finish
  Run B with `--resume`.

## Done in code (tests green before the restart: pytest, ruff, pyright)
- Leak check matches content hashes, not file names; GRADER_VERSION 3.
- Result schema v6: `entry_changed`, `tests_passed_after_setup` (decision note 0020 still
  to write). Golden runs rescored (except m7/oracle-directed-croner, stale before this).
- Study build paths: failed own code is `own_code`; `no_solution` = entry file unchanged.
- Runner: provider usage-limit stop; `stackpicks run ... --resume <run_id>` (same args as
  the original run; refuses a different matrix; budget cut by kept spend).

## Next, in order
1. Re-run `uv run pytest`, ruff, pyright (last full run was interrupted by the restart).
2. Write docs/decisions/0020 (schema v6, leak by content, entry_changed, resume).
3. Finish Run B (live, needs OG's go and the bws wrapper from docs/harbor-notes.md):
   `stackpicks run <12 scenarios> --agents codex --trials 18 --budget-usd 50 --seed 20261226
   --concurrency 2 --resume 2026-12-27T08-52-29Z-73c1`, under `caffeinate -ims`.
4. Build the regrade: restore deps from each workspace's lockfile (container with network),
   fix email verifier (STARTTLS, values from the agent's .env.example), auth setup-step
   rules (plan.md Deviations item 3), then regrade Run A and Run B at $0.
5. `stackpicks study` on both runs, report draft, export, walkthrough, STATUS.
