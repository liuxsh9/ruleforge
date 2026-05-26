import gzip
import json
from pathlib import Path

from ruleforge.core.sample import Sample
from ruleforge.io.reader import ParseError, iter_shards


def _write_jsonl(path: Path, records):
    path.write_text(
        "\n".join(json.dumps(r) for r in records) + "\n",
        encoding="utf-8",
    )


def _write_jsonl_gz(path: Path, records):
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")


def _ok(i):
    return {
        "version": "2.0.0",
        "meta_info": {"language": "en", "unique_info": {"data_id": f"id_{i}"}},
        "messages": [
            {"role": "user", "content": f"q{i}"},
            {"role": "assistant", "content": f"a{i}"},
        ],
    }


def test_reader_yields_samples(tmp_path):
    _write_jsonl(tmp_path / "a.jsonl", [_ok(1), _ok(2)])
    out = list(iter_shards(tmp_path))
    assert len(out) == 2
    items = [(s, p.name, ln) for s, p, ln in out if isinstance(s, Sample)]
    assert len(items) == 2
    assert items[0][1] == "a.jsonl"
    assert items[0][2] == 1
    assert items[1][2] == 2


def test_reader_reads_multiple_shards_in_sorted_order(tmp_path):
    _write_jsonl(tmp_path / "b.jsonl", [_ok(1)])
    _write_jsonl(tmp_path / "a.jsonl", [_ok(2)])
    names = [p.name for _, p, _ in iter_shards(tmp_path)]
    assert names == ["a.jsonl", "b.jsonl"]


def test_reader_reads_gzipped_shards(tmp_path):
    _write_jsonl_gz(tmp_path / "c.jsonl.gz", [_ok(1), _ok(2)])
    out = list(iter_shards(tmp_path))
    assert len(out) == 2


def test_reader_isolates_parse_errors(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps(_ok(1)),
                "{not: valid json",
                json.dumps({"version": "x"}),  # missing required fields
                json.dumps(_ok(2)),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    out = list(iter_shards(tmp_path))
    assert len(out) == 4
    errs = [x for x in out if isinstance(x[0], ParseError)]
    oks = [x for x in out if isinstance(x[0], Sample)]
    assert len(errs) == 2
    assert len(oks) == 2
    assert errs[0][0].line_no == 2


def test_reader_empty_dir_yields_nothing(tmp_path):
    assert list(iter_shards(tmp_path)) == []


def test_reader_empty_file(tmp_path):
    (tmp_path / "empty.jsonl").write_text("", encoding="utf-8")
    assert list(iter_shards(tmp_path)) == []


def test_reader_recurses_nested_dirs(tmp_path):
    sub = tmp_path / "nested"
    sub.mkdir()
    _write_jsonl(sub / "deep.jsonl", [_ok(1)])
    _write_jsonl(tmp_path / "top.jsonl", [_ok(2)])
    out = list(iter_shards(tmp_path))
    names = sorted(p.name for _, p, _ in out)
    assert names == ["deep.jsonl", "top.jsonl"]
