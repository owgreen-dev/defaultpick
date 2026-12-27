# Study 001: where work stands (2026-12-27)

## State
- **Run A** (Claude Code + OpenCode): `runs/2026-12-26T14-30-43Z-eda2`, all 480 trials
  valid, $120.25. `results.rescored.jsonl` has grader 3 / schema 6 (362 passes);
  `results.jsonl` still holds the original scoring. Not regraded yet.
- **Run B** (Codex): `runs/2026-12-27T08-52-29Z-73c1`, resumed 2026-12-27 06:38 at
  concurrency 1 with $43.87 of its $50 cap left. It runs from a frozen checkout,
  `../stackpicks-runb` (a git worktree at `7adf498`), so edits here can't affect it. Remove
  it with `git worktree remove` when the run is done.
- OG's decisions are in plan.md, Deviations. The latest two (2026-12-27): `.env.example`
  values are not used, and a README `python -m app.<module>` command counts as a set-up step.

## Done in code (decision 0020)
- Leak check by content, `entry_changed`, `run --resume`.
- STARTTLS in the email verifiers, the `dbsetup` verifier step, `stackpicks regrade`, and
  `works_after_setup` in `stackpicks study` (study schema v2).
- Tried on 7 real Run A trials: email 2 of 3 now pass (the third changed the function's
  signature), auth 4 of 4 pass after set-up and none as delivered.

## Next, in order
1. Library re-check of the 6 email and auth scenarios (31 trials, $0) must pass:
   `stackpicks check-library --lanes 1 scenarios/email/* scenarios/auth/*`. It updates
   `traces/golden/m5/library-check.jsonl`.
2. When Run B has finished (not before: the Mac ran out of memory with two trials at once):
   `stackpicks regrade <run> --concurrency 2`, then `stackpicks rescore <run>`, for Run A
   and Run B. About 1 minute per trial, 2 for failing auth trials. Resumable.
3. Compare the regrade with the recorded grades. Any trial that passed before and fails now
   needs a reason (restored dependencies, or a changed verifier) before the results are used.
4. Keep the original rows as `results.v5.jsonl` or similar, put the rescored rows in
   `results.jsonl`, then `stackpicks study` on both runs, report draft, export, walkthrough,
   STATUS.
