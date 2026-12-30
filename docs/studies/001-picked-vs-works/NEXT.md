# Study 001: where we are (saved 2026-12-28)

**This section is current. Everything under "Older handoff" is history.**

- Runs, regrades (rules (a) to (h)) and rescoring are complete. The regraded rows are now
  `results.jsonl` in both `runs/` folders; the first grading is `results.original.jsonl`.
  Copies of both are in `results/run-a` and `results/run-b`.
- Final, works / after set-up: Claude Code 185 / 213 of 240, OpenCode 182 / 218 of 240,
  Codex 181 / 215 of 216.
- Drafted: [report.md](report.md), tables in `results/`, `docs/walkthroughs/M9.md`,
  `docs/STATUS.md`.
- Correction: auth-py-fastapi-codex-002 does document its command in the README (wrapped
  over two lines, so rule (f) misses it). Earlier notes said it was only in chat.

## Open
**Published 2026-12-29** by OG: the repo is public and the dataset is on Hugging Face. The
steps below are done, except pushing the follow-up commit with the dataset links.

Prepared 2026-12-29: `README.md`, `dataset-card.md`, and the upload folder
`dist/huggingface/` (82 MB, ignored by git). Repo check: gitleaks finds nothing in any commit;
the commit email is already public in other repos; the M8 recording listed OG's other project
folders and is cleaned in the current files, but the old version stays in the history.
Recommended: make this repo public, history unchanged.

1. Report and repo history approved by OG, 2026-12-29. Hugging Face name: `owgreen-dev`, filled
   in everywhere. The README and report already link the dataset page.
2. OG runs, before 8am or after 5pm on weekdays:
   - `git push origin main`
   - `gh repo edit owgreen-dev/defaultpick --visibility public --accept-visibility-change-consequences`
   - `uvx --from huggingface_hub hf auth login`
   - `uvx --from huggingface_hub hf upload owgreen-dev/defaultpick-picked-vs-works dist/huggingface . --type dataset`
3. Afterwards: check both pages logged out, and
   mark M9 done in STATUS.

Done 2026-12-28: both runs exported to `dist/study-001/` (local, ignored by git) with 0
gitleaks findings, after redacting 16 reviewed values (`reviewed-findings.jsonl`, decision
0021). The worktree `../defaultpick-runb` is removed.

---

# Older handoff (2026-12-27 and 28)

**This section is current. Everything under "Older handoff" is history.**

## Done
- Run A (`2026-12-26T14-30-43Z-eda2`): 480 trials, $120.25.
- Run B (`2026-12-27T08-52-29Z-73c1`, Codex): 216 of 216 trials, none skipped, $46.59 of
  the $50 cap. No more paid runs are needed.
- Reference re-check passed for the 6 email and auth scenarios (commit `c5929bf`).
- Regrade of every non-auth trial: Run B 162, Run A 360. Saved in `runs/<run>/regrade/`.
  Neither run has been rescored since.
- 7 Run B auth trials (py-fastapi codex-001 to 007) were also regraded, before the gap
  below was found. The other auth trials are not regraded.

## Update 2026-12-28, early morning
- Rule (g) and the verifier fixes are committed (`ebc59f0`). Reference re-check of email
  and auth passed; both regrades are complete and both runs are rescored
  (`results.rescored.jsonl`; Run A's earlier one is in its `logs/`). Of 240 / 240 / 216
  trials: Claude Code works 185, after setup 210; OpenCode 182, 216; Codex 181, 215.
  Not final: see the open question.
- **Rule (h), the app's own start-up code: approved and built 2026-12-28** (last deviation
  in `plan.md`, addendum in decision 0020, `scenarios/_shared/appstart/`). It affects five
  Run A trials: auth-py-fastapi claude-code-002, 012, 018, opencode-006 and
  feature-flags-py-fastapi-opencode-011. On a scratch copy all five pass after setup, and
  the controls claude-code-010 and 014 still fail. Not committed yet.
- **Running (2026-12-28 morning), $0, from the worktree:** `check-library` for the two
  changed scenarios, then `regrade` of auth and feature-flags/py-fastapi for Run B, then
  Run A, at concurrency 2. If stopped, run the same commands again; finished trials are
  skipped. Then refresh the 2 report snapshots, rescore both runs, and continue at "Then",
  step 4.
- Re-check of the 16 other scenarios: passed, 16 of 16 (72 trials). In
  `library-check.jsonl` only run IDs, grader and detector versions and prompt labels
  changed (no agent reads the prompt in this check). 2 report snapshots refreshed. Full
  check: 1,392 passed, 33 skipped. Committed as `1e4cf21`.

## Approved and built (OG, 2026-12-27 evening)
Rule (g) and the three verifier fixes: see the last deviation in `plan.md` and the addendum
in decision 0020. Tested on 10 real Run B trials in a scratch copy: the 6 failing non-auth
trials now pass, 3 auth trials pass after rule (g), and auth-py-fastapi-codex-002 still
fails (its command is only in chat). A deliberately broken fake server gives "NOT GRADED".

Order: reference re-check of email and auth, then regrade of email and auth for Run B, then
Run A, at concurrency 1, from the worktree `../defaultpick-runb` (synced by hand with
these uncommitted changes). If it was stopped, run the regrade commands again.
**Also needed:** `defaultpick check-library` for the other scenarios whose fake servers,
envfill or Postgres start-up changed (`git status` lists them).

## Pass to fail, explained
- email-go-chi-claude-code-020: real agent bug, `StartTLS(nil)` always fails in Go.
- email-py-fastapi-codex-008: our bug, the fake server wasn't ready (fixed).

Run A's 46 non-auth failures don't come from the verifier gaps, except its one
feature-flags/py-fastapi failure (opencode-011): see rule (h).

## Then
1. Finish the re-check and regrades above.
2. `uv run defaultpick regrade <run> --scenario ... --concurrency 1` for email and auth
   (the Mac ran out of memory again on 2026-12-27; use 1). $0 and resumable: run the same
   command again. Changed hidden tests make affected trials run again.
3. `defaultpick rescore <run>` for both; explain any new pass to fail.
4. Keep the original rows under another name, put the rescored rows in `results.jsonl`,
   then study tables, report, export, M9 walkthrough, `docs/STATUS.md`.
5. Remove the worktree `../defaultpick-runb` (frozen at `089beea`, used for the regrades).


---

# Older handoff (before that)

# Study 001: where work stands (2026-12-27)

## State
- **Run A** (Claude Code + OpenCode): `runs/2026-12-26T14-30-43Z-eda2`, all 480 trials
  valid, $120.25. `results.rescored.jsonl` has grader 3 / schema 6 (362 passes);
  `results.jsonl` still holds the original scoring. Not regraded yet.
- **Run B** (Codex): `runs/2026-12-27T08-52-29Z-73c1`, **stopped at 43 of 216 valid trials**
  ($9.35 of its $50 cap). OpenAI refused trial 44 with "Quota exceeded. Check your plan and
  billing details", and the runner skipped the other 172. OG has to raise the OpenAI quota.
  Then resume at concurrency 1 with the same arguments. `--resume` now re-runs skipped and
  quota-refused trials (it used to count them as done), so the frozen checkout
  `../defaultpick-runb` (at `7adf498`) must first be moved to a commit with that fix.
- OG's decisions are in plan.md, Deviations. The latest two (2026-12-27): `.env.example`
  values are not used, and a README `python -m app.<module>` command counts as a set-up step.

## Done in code (decision 0020)
- Leak check by content, `entry_changed`, `run --resume`.
- STARTTLS in the email verifiers, the `dbsetup` verifier step, `defaultpick regrade`, and
  `works_after_setup` in `defaultpick study` (study schema v2).
- Tried on 7 real Run A trials: email 2 of 3 now pass (the third changed the function's
  signature), auth 4 of 4 pass after set-up and none as delivered.

## Next, in order
1. Library re-check of the 6 email and auth scenarios (31 trials, $0) must pass:
   `defaultpick check-library --lanes 1 scenarios/email/* scenarios/auth/*`. It updates
   `traces/golden/m5/library-check.jsonl`.
2. While no live run is going (the Mac ran out of memory with two trials at once):
   `defaultpick regrade <run> --concurrency 2`, then `defaultpick rescore <run>`, for Run A
   and Run B. About 1 minute per trial, 2 for failing auth trials. Resumable.
3. Compare the regrade with the recorded grades. Any trial that passed before and fails now
   needs a reason (restored dependencies, or a changed verifier) before the results are used.
4. Keep the original rows as `results.v5.jsonl` or similar, put the rescored rows in
   `results.jsonl`, then `defaultpick study` on both runs, report draft, export, walkthrough,
   STATUS.
