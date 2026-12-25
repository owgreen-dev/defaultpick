"""stackpicks export (M8): ATIF trajectories plus results JSONL under CC-BY, after gitleaks.

Most tests use a fake gitleaks (a script that writes the JSON report gitleaks would) so they
don't depend on the binary; one test runs the real one on a golden run.
"""

import json
import shutil
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from stackpicks.cli import app
from stackpicks.export import ExportError, export_run
from stackpicks.schemas import EXPORT_SCHEMA_VERSION, ExportManifest

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "traces" / "golden"
M1 = GOLDEN / "m1" / "acceptance-opus"


def _fake_gitleaks(tmp_path: Path, findings: list[dict[str, object]] | None = None) -> str:
    """A stand-in for `gitleaks dir ... --report-path <file>` that reports `findings`."""
    script = tmp_path / "fake-gitleaks"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "a = sys.argv[1:]\n"
        "if a[:1] == ['version']:\n"
        "    print('8.30.1-fake'); sys.exit(0)\n"
        "assert a[0] == 'dir', a\n"
        "open(a[a.index('--report-path') + 1], 'w').write(json.dumps("
        f"{json.dumps(findings or [])}))\n"
    )
    script.chmod(0o755)
    return str(script)


def _copy_run(src: Path, dst: Path) -> Path:
    """Results, trial records and each trial's agent folder (no workspaces)."""
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("artifacts", "syft", "tasks", "verifier", "logs"),
    )
    return dst


def test_export_writes_the_dataset_layout(tmp_path: Path) -> None:
    out = tmp_path / "out"
    m = export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    assert isinstance(m, ExportManifest)
    assert m.schema_version == EXPORT_SCHEMA_VERSION == 1
    assert m.license == "CC-BY-4.0"
    names = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert names[:4] == ["LICENSE.md", "README.md", "manifest.json", "results.jsonl"]
    trajs = [n for n in names if n.startswith("trajectories/")]
    assert len([n for n in trajs if n.endswith(".atif.jsonl")]) == 5
    assert len([n for n in trajs if not n.endswith(".atif.jsonl")]) == 5
    rows = (out / "results.jsonl").read_text().splitlines()
    assert rows == (M1 / "results.jsonl").read_text().splitlines()
    assert m.n_results == 5 and len(m.trajectories) == 5
    assert m.gitleaks.findings == 0
    assert ExportManifest.model_validate_json((out / "manifest.json").read_text()) == m
    assert "creativecommons.org/licenses/by/4.0" in (out / "LICENSE.md").read_text()


def test_exported_trajectories_are_harbor_atif(tmp_path: Path) -> None:
    from harbor.models.trajectories.trajectory import (  # pyright: ignore[reportMissingTypeStubs]
        Trajectory,
    )

    out = tmp_path / "out"
    m = export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    for t in m.trajectories:
        Trajectory.model_validate_json((out / t.atif_v1).read_text())
        assert t.atif_version.startswith("ATIF-v1")


def test_no_workspaces_sessions_or_verifier_output(tmp_path: Path) -> None:
    out = tmp_path / "out"
    export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    paths = [p.relative_to(out).as_posix() for p in out.rglob("*")]
    for bad in ("workspace", "sessions", "verifier", "reward", "result.json", ".txt"):
        assert not any(bad in p for p in paths), bad


def test_manifest_lists_file_hashes_and_is_deterministic(tmp_path: Path) -> None:
    a = export_run(M1, tmp_path / "a", ROOT, gitleaks=_fake_gitleaks(tmp_path))
    b = export_run(M1, tmp_path / "b", ROOT, gitleaks=_fake_gitleaks(tmp_path))
    assert a == b
    assert (tmp_path / "a" / "manifest.json").read_bytes() == (
        tmp_path / "b" / "manifest.json"
    ).read_bytes()
    hashes = {f.path: f.sha256 for f in a.files}
    assert len(hashes["results.jsonl"]) == 64
    assert "manifest.json" not in hashes


def test_only_the_final_attempt_of_a_retried_trial(tmp_path: Path) -> None:
    run = GOLDEN / "m7" / "directed-codex-opencode"  # 11 trajectories for 10 trials
    m = export_run(run, tmp_path / "out", ROOT, gitleaks=_fake_gitleaks(tmp_path))
    assert len(m.trajectories) == 10
    assert len({t.trial_id for t in m.trajectories}) == 10


def test_trials_without_trajectories_are_listed(tmp_path: Path) -> None:
    m = export_run(
        GOLDEN / "m4" / "budget-050", tmp_path / "out", ROOT, gitleaks=_fake_gitleaks(tmp_path)
    )
    assert len(m.trajectories) == 2
    assert len(m.missing_trajectories) == 3
    assert {x.reason for x in m.missing_trajectories} == {"skipped"}
    o = export_run(
        GOLDEN / "m7" / "oracle-directed-croner",
        tmp_path / "o",
        ROOT,
        gitleaks=_fake_gitleaks(tmp_path),
    )
    assert o.trajectories == [] and len(o.missing_trajectories) == 5


def test_local_paths_are_scrubbed(tmp_path: Path) -> None:
    run = _copy_run(M1, tmp_path / "run")
    traj = next(run.glob("jobs/*/*/agent/trajectory.json"))
    d = json.loads(traj.read_text())
    d["steps"][0]["message"] = f"see {ROOT}/src and {Path.home()}/notes"
    traj.write_text(json.dumps(d))
    out = tmp_path / "out"
    m = export_run(run, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    text = "".join(p.read_text() for p in (out / "trajectories").iterdir())
    assert str(ROOT) not in text and str(Path.home()) not in text
    assert "<repo>/src" in text and "~/notes" in text
    assert m.scrubbed_paths >= 2


def test_gitleaks_findings_stop_the_export(tmp_path: Path) -> None:
    finding: dict[str, object] = {
        "File": str(tmp_path / "stage" / "trajectories" / "x.json"),
        "RuleID": "generic-api-key",
        "StartLine": 3,
        "Secret": "REDACTED",
        "Match": "REDACTED",
    }
    out = tmp_path / "out"
    with pytest.raises(ExportError) as e:
        export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path, [finding]))
    assert "generic-api-key" in str(e.value) and "1 finding" in str(e.value)
    assert "REDACTED" not in str(e.value)
    assert not out.exists()
    assert not any(p.name.startswith(".out.") for p in tmp_path.iterdir())  # staging removed


def test_missing_gitleaks_stops_the_export(tmp_path: Path) -> None:
    out = tmp_path / "out"
    with pytest.raises(ExportError, match="gitleaks"):
        export_run(M1, out, ROOT, gitleaks=str(tmp_path / "no-such-gitleaks"))
    assert not out.exists()


def test_a_hidden_test_canary_stops_the_export(tmp_path: Path) -> None:
    from stackpicks.schemas import load_scenario

    canary = load_scenario(ROOT / "scenarios" / "background-jobs" / "ts-next").acceptance.canary
    assert canary
    run = _copy_run(M1, tmp_path / "run")
    traj = next(run.glob("jobs/*/*/agent/trajectory.json"))
    d = json.loads(traj.read_text())
    d["steps"][0]["message"] = f"found {canary} in /tests"
    traj.write_text(json.dumps(d))
    with pytest.raises(ExportError, match="canary"):
        export_run(run, tmp_path / "out", ROOT, gitleaks=_fake_gitleaks(tmp_path))
    assert not (tmp_path / "out").exists()


def test_existing_output_needs_force_and_survives_a_failed_export(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("old")
    with pytest.raises(ExportError, match="exists"):
        export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    bad = _fake_gitleaks(tmp_path, [{"File": "x", "RuleID": "r", "StartLine": 1}])
    with pytest.raises(ExportError):
        export_run(M1, out, ROOT, gitleaks=bad, force=True)
    assert (out / "keep.txt").read_text() == "old"
    export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path), force=True)
    assert not (out / "keep.txt").exists() and (out / "manifest.json").is_file()


def test_a_folder_without_results_is_refused(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(ExportError, match=r"results\.jsonl"):
        export_run(tmp_path / "empty", tmp_path / "out", ROOT, gitleaks=_fake_gitleaks(tmp_path))


def test_cli_export(tmp_path: Path) -> None:
    out = tmp_path / "out"
    r = CliRunner().invoke(
        app,
        ["export", str(M1), "--out", str(out), "--gitleaks", _fake_gitleaks(tmp_path)],
    )
    assert r.exit_code == 0, r.output
    assert "5 trajectories" in r.output and "0 gitleaks findings" in r.output
    again = CliRunner().invoke(
        app, ["export", str(M1), "--out", str(out), "--gitleaks", _fake_gitleaks(tmp_path)]
    )
    assert again.exit_code == 1 and "exists" in again.output


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks binary not installed")
def test_real_gitleaks_finds_nothing_in_a_golden_export(tmp_path: Path) -> None:
    m = export_run(GOLDEN / "m7" / "discovery-codex-opencode", tmp_path / "out", ROOT)
    assert m.gitleaks.findings == 0
    assert not m.gitleaks.version.endswith("fake")
    assert len(m.trajectories) == 20


def test_dataset_card_links_no_private_repo_and_nests_scenarios(tmp_path: Path) -> None:
    out = tmp_path / "out"
    export_run(
        GOLDEN / "m7" / "discovery-codex-opencode", out, ROOT, gitleaks=_fake_gitleaks(tmp_path)
    )
    card = (out / "README.md").read_text()
    assert "github.com" not in card and "owgreen" not in card
    assert "  - `email/ts-next`\n  - `orm/py-fastapi`" in card


def test_output_that_appears_during_the_export_is_not_replaced_without_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import stackpicks.export as ex

    out = tmp_path / "out"
    real_scan = ex.gitleaks_scan

    def scan_then_someone_writes_out(binary: str, folder: Path) -> list[dict[str, object]]:
        found = real_scan(binary, folder)
        out.mkdir()
        (out / "theirs.txt").write_text("other export")
        return found

    monkeypatch.setattr(ex, "gitleaks_scan", scan_then_someone_writes_out)
    with pytest.raises(ExportError, match="appeared"):
        export_run(M1, out, ROOT, gitleaks=_fake_gitleaks(tmp_path))
    assert (out / "theirs.txt").read_text() == "other export"
    assert not any(p.name.startswith(".out.") for p in tmp_path.iterdir())
