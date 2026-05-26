import json
from pathlib import Path

from ruleforge.io.writer import RunWriter
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Evidence, SampleResult
from ruleforge.io.reader import ParseError


def _sample(i):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "en", "unique_info": {"data_id": f"id_{i}"}},
        "messages": [{"role": "user", "content": f"q{i}"},
                     {"role": "assistant", "content": f"a{i}"}],
    })


def test_writer_routes_pass_and_reject(tmp_path):
    w = RunWriter(tmp_path / "run_w", dry_run=False)
    s1 = _sample(1)
    w.emit(s1, Path("shard_a.jsonl"), SampleResult(sample_id="id_1", verdict="pass", facts_hash="h"))
    s2 = _sample(2)
    w.emit(s2, Path("shard_a.jsonl"),
           SampleResult(sample_id="id_2", verdict="reject", facts_hash="h",
                        reject_codes=["pol.x"],
                        evidences=[Evidence(path="messages[1]", excerpt="...")]))
    w.mark_shard_done(Path("shard_a.jsonl"))
    w.close()

    passed = (tmp_path / "run_w" / "passed" / "shard_a.jsonl").read_text()
    rejected = (tmp_path / "run_w" / "rejected" / "shard_a.jsonl").read_text()
    assert json.loads(passed.splitlines()[0])["messages"][0]["content"] == "q1"
    rej_row = json.loads(rejected.splitlines()[0])
    assert rej_row["_reject_codes"] == ["pol.x"]
    assert rej_row["messages"][0]["content"] == "q2"

    done = (tmp_path / "run_w" / "done.txt").read_text().splitlines()
    assert "shard_a.jsonl" in done


def test_writer_dry_run_skips_passed_rejected(tmp_path):
    w = RunWriter(tmp_path / "run_dry", dry_run=True)
    s1 = _sample(1)
    w.emit(s1, Path("x.jsonl"),
           SampleResult(sample_id="id_1", verdict="reject", facts_hash="h",
                        reject_codes=["pol.x"]))
    w.close()
    assert not (tmp_path / "run_dry" / "passed").exists()
    assert not (tmp_path / "run_dry" / "rejected").exists()


def test_writer_records_parse_errors(tmp_path):
    w = RunWriter(tmp_path / "run_e", dry_run=False)
    w.emit_error(
        ParseError(Path("x.jsonl"), 3, "{bad", "json: ..."),
    )
    w.close()
    err = (tmp_path / "run_e" / "errors" / "x.jsonl").read_text()
    row = json.loads(err.splitlines()[0])
    assert row["line_no"] == 3
