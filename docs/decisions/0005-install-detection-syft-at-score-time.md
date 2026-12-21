# 0005: Install detection runs Syft on saved snapshots at score time

Date: 2026-12-20 · Milestone: M2 · Status: accepted

## Context
The spec puts Syft "inside the sandbox images" and diffs Syft package lists before and after
each trial. The M2 probe (docs/prior-art/M2.md) found two things:
- Syft reads every lockfile type we need, uv.lock included. It links packages to the project
  root only for npm and uv, though, so Syft alone can't separate direct dependencies from
  transitive ones for pnpm, yarn, poetry, pip or go.
- On a directory, Syft also reads installed Python packages in `.venv/`, so a scan must
  exclude dependency directories.

## Decision
- **Installed** = declared as a direct dependency in the final workspace's manifests, not
  declared in the fixture's, and resolved by Syft in the final workspace. This is the
  spec's funnel definition ("added to a manifest and resolved in the lockfile"). We read the
  manifests ourselves: `package.json`, `pyproject.toml` (PEP 621, PEP 735 groups, uv, Poetry),
  `requirements*.txt` (with `packaging`) and `go.mod` (`// indirect` lines skipped).
- Syft runs **when a trial is scored**, not inside the sandbox. It runs on the saved workspace
  snapshot, from `anchore/syft:v1.58.0` pinned by digest, with `--network none`, a read-only
  mount and `node_modules`, `.venv`, `.git` and `.next` excluded.
  - `rescore` has to rerun detection from saved artifacts, and a scan taken inside the
    sandbox couldn't be redone.
  - The agent image doesn't carry a tool the agent could use.
  - One Syft version serves every stack.
- The result is cached per trial at `runs/<run_id>/syft/<harbor trial dir>.json`, keyed by
  the Syft image and a sha256 of the manifests and lockfiles. `rescore` reuses the cache and
  needs no Docker unless the Syft pin or the files change.
- **No "before" scan.** The manifest diff already says what is new, and the fixture's own
  lockfile doesn't change which new declarations resolve.
- Dev dependencies (`devDependencies`, dependency groups, optional extras) count toward
  `installed` for candidates, but not toward `other_installed`, as in M1.
- Tests never run Syft: `tests/conftest.py` serves real Syft output recorded under the same
  manifest/lockfile digest (`scripts/record_syft.py`) and fails a test that has none.

## Consequences
- For `requirements.txt` without a lockfile, and for `go.mod`, Syft lists the declared
  entries, so "resolved" adds no evidence beyond the manifest for those two.
- Scoring a live run needs Docker on the host, which a live run needs anyway.
- `DETECTOR_VERSION` is 3. On the M1 golden run, all five rows are unchanged apart from the
  version.
