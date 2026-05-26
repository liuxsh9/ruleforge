import json

import pytest
from typer.testing import CliRunner

from ruleforge.cli import app

runner = CliRunner()


def _ok(i):
    return {
        "version": "2.0.0",
        "meta_info": {"language": "en",
                      "unique_info": {"data_id": f"id_{i}"}},
        "messages": [
            {"role": "user", "content": f"q{i}"},
            {"role": "assistant", "content": f"a{i}"},
        ],
    }


def test_scan_produces_outputs(tmp_path):
    inp = tmp_path / "in"
    inp.mkdir()
    (inp / "a.jsonl").write_text(
        json.dumps(_ok(1)) + "\n" + json.dumps(_ok(2)) + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    result = runner.invoke(app, ["scan", str(inp), "--out", str(out),
                                  "--status", "enforce_only"])
    assert result.exit_code == 0, result.output
    # Outputs live under run_dir = out/run_<id>
    run_dirs = [p for p in out.iterdir() if p.is_dir()]
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]
    assert (run_dir / "verdicts.parquet").exists()
    assert (run_dir / "done.txt").exists()


def test_verify_reports_success(tmp_path):
    result = runner.invoke(app, ["verify"])
    assert result.exit_code == 0, result.output
    assert "OK" in result.output or "PASS" in result.output


def test_explain_finds_sample_and_prints_facts(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text(
        json.dumps(_ok(42)) + "\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["explain", str(inp), "id_42"])
    assert result.exit_code == 0, result.output
    assert "id_42" in result.output
    assert "verdict" in result.output.lower()


def test_explain_missing_sample_id_errors(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text(json.dumps(_ok(1)) + "\n", encoding="utf-8")
    result = runner.invoke(app, ["explain", str(inp), "nonexistent"])
    assert result.exit_code != 0
    assert "not found" in (result.output + (result.stderr or "")).lower()
