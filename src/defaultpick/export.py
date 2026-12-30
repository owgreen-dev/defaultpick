"""defaultpick export (M8): a run as an open dataset (decision 0018).

The export holds the run's results rows and, per trial, the ATIF trajectories Harbor wrote
(ATIF-v1.x `trajectory.json`, checked against Harbor's own model, and ATIF-v2
`trajectory.atif.jsonl` when present), plus a dataset card, a CC-BY-4.0 notice and a
manifest with file hashes. It leaves out agent workspaces, native session files, raw CLI
logs and verifier output (decided with OG on 2026-12-25).

Nothing is written to the output unless every check passes. The export is built in a
staging folder next to it; local paths are scrubbed; a hidden-test canary anywhere stops
it; then gitleaks scans exactly the staged files, and only a clean scan moves the staging
folder into place. Findings a person has reviewed (listed by SHA-256, never by value) are
replaced with [redacted] before that scan; anything else still stops the export (0021).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from harbor.models.trajectories.trajectory import (  # pyright: ignore[reportMissingTypeStubs]
    Trajectory,
)

from defaultpick import __version__
from defaultpick.schemas import (
    ExportedTrajectory,
    ExportManifest,
    FileHash,
    GitleaksScan,
    MissingTrajectory,
    Scenario,
    TrialRecord,
    TrialResult,
    load_scenario,
)

REDACTED = "[redacted]"

EXCLUDED = [
    "agent workspaces (the code agents wrote) and their dependency folders",
    "native agent session files and raw CLI output (agent/sessions, agent/*.txt)",
    "verifier output and hidden acceptance tests",
    "Harbor result.json and config.json (local paths, environment details)",
    "LiteLLM proxy logs and keys",
]

LICENSE_TEXT = """\
# License

This dataset is licensed under the Creative Commons Attribution 4.0 International License
(CC BY 4.0): https://creativecommons.org/licenses/by/4.0/

Legal code: https://creativecommons.org/licenses/by/4.0/legalcode

Attribution: {attribution}

You may share and adapt it for any purpose, including commercially, as long as you give
appropriate credit, link to the license and say whether you made changes.

Trajectories record what coding agents and models produced while running DefaultPick
scenarios. Third-party terms for agent or model output may also apply to that content.
"""


class ExportError(Exception):
    """The export was refused or failed; nothing was written to the output folder."""


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class _Scrubber:
    """Replace local paths with placeholders: the repo root with <repo>, home with ~."""

    def __init__(self, repo_root: Path) -> None:
        pairs = [(str(repo_root.resolve()), "<repo>"), (str(repo_root), "<repo>")]
        pairs.append((str(Path.home()), "~"))
        seen: set[str] = set()
        self.pairs = [(a, b) for a, b in pairs if a not in seen and not seen.add(a)]
        self.count = 0

    def __call__(self, text: str) -> str:
        for old, new in self.pairs:
            n = text.count(old)
            if n:
                self.count += n
                text = text.replace(old, new)
        return text


def _records(run_dir: Path) -> dict[str, TrialRecord]:
    d = run_dir / "trials"
    if not d.is_dir():
        return {}
    recs = (TrialRecord.model_validate_json(p.read_text()) for p in sorted(d.glob("*.json")))
    return {r.trial_id: r for r in recs}


def _trajectory(
    run_dir: Path, row: TrialResult, rec: TrialRecord | None
) -> tuple[Path | None, str]:
    """(the trial's ATIF-v1 file, '') or (None, why there is none)."""
    if row.outcome == "skipped" or (rec is not None and rec.status == "skipped"):
        return None, "skipped"
    if rec is None or rec.harbor_trial_dir is None:
        return None, "no trial dir"
    f = run_dir / rec.harbor_trial_dir / "agent" / "trajectory.json"
    if not f.is_file():
        return None, "no trajectory"
    return f, ""


def _gitleaks_version(binary: str) -> str:
    try:
        done = subprocess.run([binary, "version"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        raise ExportError(
            f"gitleaks could not run ({binary}): {e}. Install gitleaks "
            "(https://github.com/gitleaks/gitleaks); export never writes unscanned data."
        ) from e
    return done.stdout.strip()


def gitleaks_scan(
    binary: str, folder: Path, *, show_values: bool = False
) -> list[dict[str, object]]:
    """Findings in `folder`. Runs with an empty ignore path so a .gitleaksignore in the
    current folder can't hide anything. show_values is for `_values` only: the found values
    then pass through a private temporary file that is deleted at once."""
    with tempfile.TemporaryDirectory(prefix="defaultpick-gitleaks-") as tmp:
        report = Path(tmp) / "report.json"
        cmd = [binary, "dir", str(folder), "--no-banner"]
        cmd += [] if show_values else ["--redact"]
        cmd += ["--report-format", "json", "--report-path", str(report), "--exit-code", "0"]
        cmd += ["--log-level", "error", "--gitleaks-ignore-path", tmp]
        try:
            done = subprocess.run(cmd, capture_output=True, text=True)
        except OSError as e:
            raise ExportError(f"gitleaks could not run ({binary}): {e}") from e
        if done.returncode != 0 or not report.is_file():
            tail = (done.stderr or done.stdout).strip()[-400:]
            raise ExportError(f"gitleaks failed (exit {done.returncode}): {tail}")
        return json.loads(report.read_text() or "[]")


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _values(binary: str, folder: Path) -> dict[tuple[str, object, object], list[str]]:
    """Found values by (file name, line, rule). Never print or store them, only hashes."""
    out: dict[tuple[str, object, object], list[str]] = {}
    for f in gitleaks_scan(binary, folder, show_values=True):
        if value := str(f.get("Secret") or ""):
            key = (Path(str(f.get("File", "?"))).name, f.get("StartLine"), f.get("RuleID"))
            out.setdefault(key, []).append(value)
    return out


def read_reviewed(path: Path) -> set[str]:
    """SHA-256 hashes from a review file: JSON lines of {"sha256", "why", ...}."""
    try:
        lines = Path(path).read_text().splitlines()
    except OSError as e:
        raise ExportError(f"can't read the review file {path}: {e}") from e
    hashes: set[str] = set()
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
            digest, why = entry["sha256"], entry["why"]
        except (ValueError, KeyError, TypeError) as e:
            raise ExportError(f"{path}:{n} needs a JSON object with sha256 and why") from e
        if not re.fullmatch(r"[0-9a-f]{64}", str(digest)) or not why:
            raise ExportError(f"{path}:{n} needs a full SHA-256 and a reason")
        hashes.add(digest)
    return hashes


def _redact_reviewed(binary: str, stage: Path, reviewed: set[str]) -> int:
    """Replace every reviewed value in the staged files; returns how many distinct values."""
    found = {v for vs in _values(binary, stage).values() for v in vs if _hash(v) in reviewed}
    for p in sorted(stage.rglob("*")) if found else []:
        if p.is_file():
            old = text = p.read_text()
            for v in sorted(found, key=len, reverse=True):
                text = text.replace(v, REDACTED)
            if text != old:
                p.write_text(text)
    return len(found)


def _card(m: ExportManifest) -> str:
    agents = ", ".join(m.agents) or "none"
    scen = "\n".join(f"  - `{s}`" for s in m.scenarios) or "  - none"
    missing = (
        f"{len(m.missing_trajectories)} trials have no trajectory (skipped, infra errors, or "
        "agents that write none, such as the oracle); the manifest lists them with a reason."
        if m.missing_trajectories
        else "Every trial has a trajectory."
    )
    excluded = "\n".join(f"- {x}" for x in m.excluded)
    versions = ", ".join(f"v{v}" for v in m.result_schema_versions)
    plural, was = ("", "was") if m.redacted_values == 1 else ("s", "were")
    redacted = (
        f"\n{m.redacted_values} value{plural} that a secret scanner flagged, such as session "
        f"tokens from the agents' own\ntest apps, {was} replaced with `{REDACTED}`.\n"
        if m.redacted_values
        else ""
    )
    return f"""\
# DefaultPick run `{m.run_id}`

Results and agent trajectories from one DefaultPick run. DefaultPick measures whether coding
agents mention, pick, install and correctly use libraries.

- Scenarios:
{scen}
- Agents: {agents}
- Trials: {m.n_results} result rows, {len(m.trajectories)} trajectories. {missing}
- License: CC BY 4.0 ({m.license_url}). Attribution: {m.attribution}.
- Exported by DefaultPick {m.stackpicks_version}; gitleaks {m.gitleaks.version} found
  {m.gitleaks.findings} findings.

## Files

- `results.jsonl`: one row per trial (result schema {versions}): which libraries the
  agent mentioned, picked (and whether through a package or the provider's HTTP API),
  installed, whether the hidden tests passed, and turns, tokens and cost.
- `trajectories/<trial_id>.json`: the agent's trajectory in ATIF-v1.x, as written by
  Harbor and checked against Harbor's ATIF model.
- `trajectories/<trial_id>.atif.jsonl`: the same trajectory in ATIF-v2, when Harbor wrote
  one.
- `manifest.json`: what is in the export, what was left out, and a SHA-256 per file.

## Left out

{excluded}

Local paths in trajectories were replaced with `<repo>` and `~` ({m.scrubbed_paths}
replacements).
{redacted}"""


def export_run(
    run_dir: Path,
    out: Path,
    repo_root: Path,
    *,
    attribution: str = "DefaultPick",
    gitleaks: str = "gitleaks",
    force: bool = False,
    reviewed: Path | None = None,
) -> ExportManifest:
    """Export one run as a CC-BY dataset in `out`. Raises ExportError, writing nothing.

    reviewed: a review file (`read_reviewed`); only the values it lists are redacted."""
    run_dir, out = Path(run_dir), Path(out)
    allowed = read_reviewed(reviewed) if reviewed is not None else set[str]()
    results = run_dir / "results.jsonl"
    if not results.is_file():
        raise ExportError(f"no results.jsonl in {run_dir}")
    if out.exists() and not force:
        raise ExportError(f"{out} exists; pass --force to replace it")
    lines = [x for x in results.read_text().splitlines() if x.strip()]
    rows = [TrialResult.model_validate_json(x) for x in lines]
    if not rows:
        raise ExportError(f"{results} has no rows")
    recs = _records(run_dir)
    scenarios: dict[str, Scenario] = {}
    for sid in sorted({r.scenario_id for r in rows}):
        sdir = Path(repo_root) / "scenarios" / sid
        if not (sdir / "scenario.yaml").is_file():
            raise ExportError(f"scenario {sid} isn't in {repo_root}/scenarios")
        scenarios[sid] = load_scenario(sdir)

    out.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=out.parent))
    try:
        scrub = _Scrubber(Path(repo_root))
        (stage / "trajectories").mkdir()
        got: list[ExportedTrajectory] = []
        missing: list[MissingTrajectory] = []
        for row in rows:
            src, why = _trajectory(run_dir, row, recs.get(row.trial_id))
            if src is None:
                missing.append(MissingTrajectory(trial_id=row.trial_id, reason=why))
                continue
            text = src.read_text()
            try:
                version = Trajectory.model_validate_json(text).schema_version
            except ValueError as e:
                first = str(e).splitlines()[0]
                missing.append(
                    MissingTrajectory(trial_id=row.trial_id, reason=f"invalid ATIF: {first}")
                )
                continue
            v1 = f"trajectories/{row.trial_id}.json"
            (stage / v1).write_text(scrub(text))
            v2: str | None = None
            src2 = src.with_name("trajectory.atif.jsonl")
            if src2.is_file():
                v2 = f"trajectories/{row.trial_id}.atif.jsonl"
                (stage / v2).write_text(scrub(src2.read_text()))
            got.append(
                ExportedTrajectory(
                    trial_id=row.trial_id, atif_v1=v1, atif_v2=v2, atif_version=str(version)
                )
            )
        (stage / "results.jsonl").write_text(scrub("\n".join(lines) + "\n"))
        (stage / "LICENSE.md").write_text(LICENSE_TEXT.format(attribution=attribution))

        for s in scenarios.values():
            canary = s.acceptance.canary
            if not canary:
                continue
            for p in sorted(stage.rglob("*")):
                if p.is_file() and canary in p.read_text(errors="ignore"):
                    rel = p.relative_to(stage).as_posix()
                    raise ExportError(
                        f"the hidden-test canary of {s.id} appears in {rel}: the hidden "
                        "tests would leak, so nothing was exported"
                    )

        n_redacted = _redact_reviewed(gitleaks, stage, allowed) if allowed else 0
        for t in got if n_redacted else []:  # redacting must leave valid ATIF
            Trajectory.model_validate_json((stage / t.atif_v1).read_text())

        def manifest(scan: GitleaksScan, files: list[FileHash]) -> ExportManifest:
            return ExportManifest(
                run_id=rows[0].run_id,
                stackpicks_version=__version__,
                attribution=attribution,
                scenarios=sorted(scenarios),
                agents=sorted({r.agent for r in rows}),
                n_results=len(rows),
                result_schema_versions=sorted({r.schema_version for r in rows}),
                trajectories=got,
                missing_trajectories=missing,
                excluded=EXCLUDED,
                scrubbed_paths=scrub.count,
                redacted_values=n_redacted,
                gitleaks=scan,
                files=files,
            )

        # Everything is written in its final form first, the card and manifest saying the
        # scan found nothing; then gitleaks scans exactly this tree, and any finding drops
        # it. So what gets published is what was scanned.
        scan = GitleaksScan(version=_gitleaks_version(gitleaks), findings=0)
        (stage / "README.md").write_text(_card(manifest(scan, [])))
        files = [
            FileHash(path=p.relative_to(stage).as_posix(), sha256=_sha256(p))
            for p in sorted(stage.rglob("*"))
            if p.is_file()
        ]
        m = manifest(scan, files)
        (stage / "manifest.json").write_text(m.model_dump_json(indent=2) + "\n")
        findings = gitleaks_scan(gitleaks, stage)
        if findings:
            where: list[str] = []
            values = _values(gitleaks, stage)
            for f in findings:
                path = str(f.get("File", "?"))
                try:
                    path = Path(path).resolve().relative_to(stage.resolve()).as_posix()
                except ValueError:
                    path = Path(path).name
                key = (Path(path).name, f.get("StartLine"), f.get("RuleID"))
                digest = f" sha256:{_hash(values[key].pop(0))}" if values.get(key) else ""
                where.append(f"  {path}:{f.get('StartLine', '?')} {f.get('RuleID', '?')}{digest}")
            raise ExportError(
                f"gitleaks: {len(findings)} finding(s) in the export, so nothing was "
                "written:\n" + "\n".join(where)
            )

        if out.exists():
            if not force:
                raise ExportError(f"{out} appeared while exporting; pass --force to replace it")
            # force: replace only now that the new export is complete and clean
            old = Path(tempfile.mkdtemp(prefix=f".{out.name}.old.", dir=out.parent))
            out.rename(old / "x")
            shutil.rmtree(old, ignore_errors=True)
        try:
            stage.rename(out)
        except OSError as e:  # another export got there between the check and the rename
            raise ExportError(f"{out} appeared while exporting ({e}); nothing replaced") from e
        return m
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


__all__ = ["EXCLUDED", "ExportError", "export_run", "gitleaks_scan", "read_reviewed"]
