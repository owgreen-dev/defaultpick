# 0023: StackPicks is now DefaultPick

Status: accepted by OG, 2026-12-30.

**Why.** At least three unrelated sites already use the name StackPicks (stackpicks.dev,
stack-picks.com, stackpicks.io), and one is a directory of open-source developer tools. The
project had no stars, forks or dataset downloads yet, so changing the name cost little.
DefaultPick says what is measured: what an agent picks when nobody names a library. The name
was free on PyPI, npm, GitHub and Hugging Face that day; no trademark search was made.

**Changed:** the package, command, repo, dataset name, GitHub Action, skill and current docs.
The first release under the new name is 0.2.0, because the command and import name changed.

**Kept on purpose**
- Recorded runs (`traces/`), study results, the study plan, and earlier decision and prior-art
  notes. They are dated records.
- The `stackpicks_version` field in manifests and exports. Renaming it would change the schema
  and stop recorded runs from loading.
- Everything under `scenarios/`, `images/` and `fixtures/`: fake keys, certificate names, the
  sandbox's git identity and the `STACKPICKS_*` verifier switches. Agents and hidden tests saw
  these in study 001, and changing them would alter the benchmark without improving it.

`tests/test_name.py` holds the exact list and fails if the old name comes back elsewhere.

**The old PyPI package.** PyPI can't rename a project. `legacy/stackpicks` is a last release
that installs `defaultpick`, prints a reminder and passes the command on. It is published once,
by hand, with `retire-stackpicks.yml`.
