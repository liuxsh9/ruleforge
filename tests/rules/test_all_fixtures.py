from __future__ import annotations

import pytest

from ruleforge.core.contract import (
    count_by_rule,
    discover_fixtures,
    min_neg_fixtures,
    min_pos_fixtures,
)
from ruleforge.core.engine import Engine, RuleSet
from tests.rules.conftest import RULES_ROOT


def _signal_truthy(v):
    if v is None:
        return False
    if isinstance(v, (bool, int, float, str, list, tuple, dict, set)):
        return bool(v)
    return True


def test_fixture_counts_meet_minimum(loaded_rules):
    cases = discover_fixtures(RULES_ROOT) if RULES_ROOT.is_dir() else []
    counts = count_by_rule(cases)
    rule_kinds = {
        **{rid: "signal" for rid in loaded_rules.signals},
        **{rid: "policy" for rid in loaded_rules.policies},
    }
    shortfalls = []
    for rid, kind in rule_kinds.items():
        pos = counts.get((rid, "pos"), 0)
        neg = counts.get((rid, "neg"), 0)
        mpos = min_pos_fixtures(kind)
        mneg = min_neg_fixtures(kind)
        if pos < mpos or neg < mneg:
            shortfalls.append(
                f"{rid} ({kind}): pos={pos}/{mpos}, neg={neg}/{mneg}"
            )
    assert not shortfalls, "fixture shortfall:\n" + "\n".join(shortfalls)


def test_fixture_case(loaded_rules, fixture_case):
    c = fixture_case
    if c.kind == "signal":
        entry = loaded_rules.signals[c.rule_id]
        value = entry.fn(c.sample)
        if c.label == "pos":
            assert _signal_truthy(value), (
                f"{c.path} expected truthy signal value, got {value!r}"
            )
        else:
            assert not _signal_truthy(value), (
                f"{c.path} expected falsy signal value, got {value!r}"
            )
    else:
        rs = RuleSet.from_registry(
            meta_index=loaded_rules.meta_index,
            policy_whitelist={c.rule_id},
        )
        result = Engine(rs, mode="shadow_inclusive").run(c.sample)
        if c.label == "pos":
            assert c.rule_id in result.reject_codes, (
                f"{c.path} expected policy {c.rule_id} to reject, "
                f"got codes={result.reject_codes}"
            )
        else:
            assert c.rule_id not in result.reject_codes, (
                f"{c.path} expected policy {c.rule_id} NOT to reject, "
                f"got codes={result.reject_codes}"
            )
