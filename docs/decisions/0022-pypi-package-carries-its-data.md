# 0022: the PyPI package carries its data

Status: accepted by OG (publish to PyPI), 2026-12-29.

## Context
The first test build held only the Python code. Outside the repo almost every command failed:
the code looked for scenarios, starter apps, images, the LiteLLM config and recorded results in
the repo's folders. Installed tools (`uvx`, `uv tool`, pipx) also couldn't find `harbor`,
because only our own command is put on PATH.

## Decision
- The wheel includes `scenarios/`, `fixtures/`, `images/`, `infra/litellm/` and the recorded
  `results.jsonl` files under `stackpicks/_data/`, in the same layout as the repo (1.5 MB).
  `stackpicks.paths.data_root()` picks the repo when run from source, else `_data/`.
- The build backend is hatchling instead of `uv_build`, which can't include folders outside
  the Python package.
- Recorded traces (about 100 MB) stay out. The golden result files are listed one by one, so
  a wheel built straight from a checkout (`pip install git+https://...`) doesn't take them.
- The CLI accepts scenario ids (`email/ts-next`) from any folder and recorded runs by name
  (`golden/m7/...`). `stackpicks scenarios` lists the ids.
- Harbor's command is looked up next to the running Python first.
- Releases run in GitHub Actions with PyPI Trusted Publishing, as x12sdk does: no token.

`tests/test_package.py` compares the wheel's data with the files git tracks.

## Consequences
- The hidden tests ship in the package. They were already public in the repo.
- Dependencies are pinned exactly, because Harbor's flags and formats change between versions.
  So StackPicks is best installed as a tool, in its own environment.
