from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from ruleforge.core.contract import (
    FixtureCase,
    count_by_rule,
    discover_fixtures,
    min_neg_fixtures,
    min_pos_fixtures,
)


def _write_meta(rule_dir: Path, rid: str, kind: str, deps=None):
    rule_dir.mkdir(parents=True, exist_ok=True)
    (rule_dir / "meta.yaml").write_text(
        f"id: {rid}\nkind: {kind}\nowner: t\nstatus: enforce\n"
        f"fpr_bound: 0.0\ndescription: t\n"
        f"depends_on: {deps or []}\n",
        encoding="utf-8",
    )
    (rule_dir / "rule.py").write_text("# stub\n", encoding="utf-8")


def _sample_json() -> dict:
    return {
        "version": "2.0.0",
        "meta_info": {
            "language": "zh",
            "category": "code",
            "unique_info": {"data_id": "sha256:v1:abc"},
        },
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "content": "a"},
        ],
    }


def _write_fixture(rule_dir: Path, label: str, name: str):
    d = rule_dir / "fixtures" / label
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(
        json.dumps(_sample_json()), encoding="utf-8"
    )


def test_discover_fixtures_empty_root(tmp_path):
    assert discover_fixtures(tmp_path) == []


def test_discover_fixtures_signal_and_policy(tmp_path):
    sig_dir = tmp_path / "signals" / "sig_x"
    pol_dir = tmp_path / "policies" / "pol_y"
    _write_meta(sig_dir, "sig.x", "signal")
    _write_meta(pol_dir, "pol.y", "policy", deps=["sig.x"])
    _write_fixture(sig_dir, "pos", "001")
    _write_fixture(sig_dir, "pos", "002")
    _write_fixture(sig_dir, "neg", "001")
    _write_fixture(pol_dir, "pos", "001")
    _write_fixture(pol_dir, "neg", "001")
    _write_fixture(pol_dir, "neg", "002")

    cases = discover_fixtures(tmp_path)
    assert len(cases) == 6
    by = {(c.rule_id, c.label, c.path.stem): c for c in cases}
    assert ("sig.x", "pos", "001") in by
    assert by[("sig.x", "pos", "001")].kind == "signal"
    assert by[("pol.y", "neg", "002")].kind == "policy"


def test_discover_fixtures_skips_rule_without_meta(tmp_path):
    d = tmp_path / "signals" / "lonely"
    (d / "fixtures" / "pos").mkdir(parents=True)
    (d / "fixtures" / "pos" / "001.json").write_text(
        json.dumps(_sample_json()), encoding="utf-8"
    )
    assert discover_fixtures(tmp_path) == []


def test_count_by_rule(tmp_path):
    sig_dir = tmp_path / "signals" / "sig_x"
    _write_meta(sig_dir, "sig.x", "signal")
    _write_fixture(sig_dir, "pos", "001")
    _write_fixture(sig_dir, "pos", "002")
    _write_fixture(sig_dir, "neg", "001")
    counts = count_by_rule(discover_fixtures(tmp_path))
    assert counts[("sig.x", "pos")] == 2
    assert counts[("sig.x", "neg")] == 1


def test_min_fixtures_defaults(monkeypatch):
    monkeypatch.delenv("RULEFORGE_MIN_POS_FIXTURES", raising=False)
    monkeypatch.delenv("RULEFORGE_MIN_NEG_FIXTURES", raising=False)
    monkeypatch.delenv("RULEFORGE_MIN_POS_FIXTURES_SIGNAL", raising=False)
    monkeypatch.delenv("RULEFORGE_MIN_NEG_FIXTURES_POLICY", raising=False)
    assert min_pos_fixtures("signal") == 3
    assert min_neg_fixtures("policy") == 3


def test_min_fixtures_env_override(monkeypatch):
    monkeypatch.setenv("RULEFORGE_MIN_POS_FIXTURES", "5")
    monkeypatch.setenv("RULEFORGE_MIN_NEG_FIXTURES_POLICY", "7")
    assert min_pos_fixtures("signal") == 5
    assert min_pos_fixtures("policy") == 5
    assert min_neg_fixtures("policy") == 7
