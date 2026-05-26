from pathlib import Path
import polars as pl

from ruleforge.core.fact_bag import FactBag
from ruleforge.core.fact_store import FactStore
from ruleforge.core.verdict import Evidence, SampleResult


def test_fact_store_writes_verdicts_and_facts(tmp_path):
    store = FactStore(tmp_path / "run_1")
    fb = FactBag(
        {"sig.a": True, "sig.b": 3},
        {"sig.a": "v1", "sig.b": "v1"},
    )
    res = SampleResult(
        sample_id="id_1", verdict="reject", facts_hash=fb.content_hash(),
        reject_codes=["pol.x"],
        evidences=[Evidence(path="messages[0]", excerpt="...")],
    )
    store.record(res, fb)
    store.close()

    v = pl.read_parquet(tmp_path / "run_1" / "verdicts.parquet")
    f = pl.read_parquet(tmp_path / "run_1" / "facts.parquet")
    assert v.shape[0] == 1
    assert v["sample_id"][0] == "id_1"
    assert v["verdict"][0] == "reject"
    assert f.shape[0] == 2
    assert set(f["signal_id"].to_list()) == {"sig.a", "sig.b"}


def test_fact_store_hit_counts(tmp_path):
    store = FactStore(tmp_path / "run_2")
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    store.record(
        SampleResult(sample_id="1", verdict="reject", facts_hash=fb.content_hash(),
                     reject_codes=["pol.x"]),
        fb,
    )
    store.record(
        SampleResult(sample_id="2", verdict="reject", facts_hash=fb.content_hash(),
                     reject_codes=["pol.x", "pol.y"]),
        fb,
    )
    store.close()

    import json
    hc = json.loads((tmp_path / "run_2" / "hit_counts.json").read_text())
    assert hc["pol.x"] == 2
    assert hc["pol.y"] == 1
    assert hc["sig.a"] == 2
