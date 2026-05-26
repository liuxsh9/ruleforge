from __future__ import annotations

import json
from pathlib import Path

import polars as pl
from typer.testing import CliRunner

from ruleforge.cli import app

runner = CliRunner()

SMOKE = Path(__file__).parent / "fixtures" / "smoke.jsonl"

EXPECTED: dict[str, str] = {
    "smoke_01": "pass",
    "smoke_02": "pass",
    "smoke_03": "reject",
    "smoke_04": "pass",
    "smoke_05": "reject",
    "smoke_06": "reject",
    "smoke_07": "reject",
    "smoke_08": "pass",
    "smoke_09": "reject",
    "smoke_10": "reject",
}

EXPECTED_CODES: dict[str, str] = {
    "smoke_03": "pol.lang.zh_user_en_assistant",
    "smoke_05": "pol.format.surrounding_ws",
    "smoke_06": "pol.format.empty_assistant",
    "smoke_07": "pol.format.code_outside_fence",
    "smoke_09": "pol.structure.assistant_missing",
    "smoke_10": "pol.format.reasoning_leaked_into_content",
}


def _run_scan(tmp_path: Path) -> Path:
    input_dir = tmp_path / "in"
    input_dir.mkdir()
    (input_dir / "smoke.jsonl").write_text(
        SMOKE.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "scan",
            str(input_dir),
            "--out",
            str(out),
            "--status",
            "shadow_inclusive",
        ],
    )
    assert result.exit_code == 0, result.output
    return next(out.iterdir())


def test_smoke_scan_produces_expected_verdicts(tmp_path):
    run_dir = _run_scan(tmp_path)
    verdicts = pl.read_parquet(run_dir / "verdicts.parquet")
    got = {row["sample_id"]: row["verdict"] for row in verdicts.iter_rows(named=True)}

    mismatches = []
    for sid, expected in EXPECTED.items():
        if got.get(sid) != expected:
            mismatches.append(
                f"{sid}: expected {expected!r}, got {got.get(sid)!r}"
            )
    assert not mismatches, "\n".join(mismatches)


def test_smoke_rejected_samples_routed_to_rejected_dir(tmp_path):
    run_dir = _run_scan(tmp_path)
    rejected_files = list((run_dir / "rejected").glob("*.jsonl"))
    assert rejected_files, "expected at least one rejected shard file"
    lines = rejected_files[0].read_text(encoding="utf-8").strip().splitlines()
    expected_rejects = sum(1 for v in EXPECTED.values() if v == "reject")
    assert len(lines) == expected_rejects
    for raw in lines:
        record = json.loads(raw)
        assert "_reject_codes" in record
        assert record["_reject_codes"], record


def test_smoke_each_reject_has_expected_code(tmp_path):
    run_dir = _run_scan(tmp_path)
    verdicts = pl.read_parquet(run_dir / "verdicts.parquet")
    by_id = {
        row["sample_id"]: row for row in verdicts.iter_rows(named=True)
    }
    for sid, code in EXPECTED_CODES.items():
        row = by_id.get(sid)
        assert row is not None, f"missing verdict row for {sid}"
        codes = json.loads(row["reject_codes"])
        assert code in codes, f"{sid}: expected {code!r} in {codes!r}"


def test_smoke_passed_samples_routed_to_passed_dir(tmp_path):
    run_dir = _run_scan(tmp_path)
    passed_files = list((run_dir / "passed").glob("*.jsonl"))
    assert passed_files, "expected at least one passed shard file"
    lines = passed_files[0].read_text(encoding="utf-8").strip().splitlines()
    expected_passes = sum(1 for v in EXPECTED.values() if v == "pass")
    assert len(lines) == expected_passes
