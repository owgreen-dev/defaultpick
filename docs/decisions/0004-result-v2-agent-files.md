# 0004: Trial result v2 records agent instruction files

Date: 2026-12-20 · Milestone: M1 · Status: accepted

## Context
`next dev` in Next.js 16.5 writes an `AGENTS.md` at the project root (harbor-notes gotcha 8).
In acceptance trial 001 the agent started the dev server and then read that file. SPEC rules
out agent config files unless a scenario supplies one on purpose. The only switch is
`agentRules: false` in `next.config.ts`, which agents can see.

## Decision
- Keep Next's default. Real projects get the file, so the fixture does too.
- Record per trial which agent instruction files appeared. The trial result gains
  `agent_files: list[str]` (default `[]`), and `schema_version` goes from 1 to 2.
  `DETECTOR_VERSION` goes from "1" to "2".
- A file counts when it is at the root of the final workspace and the fixture did not ship
  it. Checked names: `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`, `GEMINI.md`,
  `.cursorrules`, `.windsurfrules`, `.github/copilot-instructions.md`. Nested copies (for
  example `node_modules/next/AGENTS.md`) don't count.
- The report prints "`<file>` appeared in k/n trials" under the funnel table.

## Rejected: matching file names in tool calls
The first version also counted a file when a tool call named it at the project root, to catch
a file created and deleted within one trial. On the golden run it flagged trial 003, where the
agent ran `cat README* CLAUDE.md 2>/dev/null` and no `CLAUDE.md` existed. A name in a command
shows that the agent looked for the file, not that the file existed. A file created and deleted
within one trial is now missed. No trial has done that so far.

## Compatibility
- v1 rows still load (`schema_version: Literal[1, 2]`); for them `agent_files` reads as `[]`.
- The golden acceptance run keeps the live run's rows in `results.v1.jsonl`. `results.jsonl`
  now holds the v2 rows from `stackpicks rescore`. A test checks that the two differ only in
  `schema_version`, `detector_version` and `agent_files`.
- Result on that run: `AGENTS.md` appeared in 1/5 trials (001); no other files appeared.
