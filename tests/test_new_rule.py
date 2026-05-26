from __future__ import annotations

import textwrap
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ruleforge.core.llm import LLMResponse
from ruleforge.core.new_rule import (
    DraftFiles,
    NewRuleError,
    _rule_dir_for,
    _validate_draft,
    draft_new_rule,
    parse_response,
)
from ruleforge.core.meta import RuleMeta


def _src(s: str) -> str:
    return textwrap.dedent(s).lstrip("\n")


GOOD_SIGNAL_RESPONSE = """\
=== FILE: rule.py ===
from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

@signal(id="sig.demo.ends_with_question")
def ends_with_question(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if not content:
        return False
    return content.rstrip().endswith(("?", "？"))
=== FILE: meta.yaml ===
id: sig.demo.ends_with_question
kind: signal
owner: lxs
status: shadow
fpr_bound: 0.0
description: last assistant message ends with '?'
"""

GOOD_POLICY_RESPONSE = """\
=== FILE: rule.py ===
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject

@policy(id="pol.demo.thing", depends_on=["sig.demo.ends_with_question"])
def thing(facts: FactBag):
    if facts["sig.demo.ends_with_question"]:
        return Reject(code="pol.demo.thing", evidence=Evidence(path="x", excerpt="y"))
    return None
=== FILE: meta.yaml ===
id: pol.demo.thing
kind: policy
owner: lxs
status: shadow
fpr_bound: 0.01
description: rejects when ends with question mark
depends_on:
  - sig.demo.ends_with_question
"""


def test_parse_response_two_blocks():
    d = parse_response(GOOD_SIGNAL_RESPONSE)
    assert "@signal" in d.rule_py
    assert "id: sig.demo.ends_with_question" in d.meta_yaml


def test_parse_response_missing_block():
    with pytest.raises(NewRuleError) as ei:
        parse_response("=== FILE: rule.py ===\nx = 1\n")
    assert "meta.yaml" in str(ei.value)


def test_parse_response_with_prose_around():
    """Tolerate leading/trailing prose — graceful when LLM disobeys slightly."""
    text = "Sure, here you go:\n\n" + GOOD_SIGNAL_RESPONSE + "\n\nHope that helps!"
    d = parse_response(text)
    assert "ends_with_question" in d.rule_py


def test_validate_draft_happy_signal():
    d = parse_response(GOOD_SIGNAL_RESPONSE)
    meta, kind = _validate_draft(d)
    assert kind == "signal"
    assert meta.id == "sig.demo.ends_with_question"


def test_validate_draft_happy_policy():
    d = parse_response(GOOD_POLICY_RESPONSE)
    meta, kind = _validate_draft(d)
    assert kind == "policy"
    assert meta.depends_on == ["sig.demo.ends_with_question"]


def test_validate_draft_id_mismatch():
    bad = GOOD_SIGNAL_RESPONSE.replace(
        "id: sig.demo.ends_with_question",
        "id: sig.demo.OTHER",
        1,
    )
    with pytest.raises(NewRuleError) as ei:
        _validate_draft(parse_response(bad))
    assert "id mismatch" in str(ei.value)


def test_validate_draft_status_must_be_shadow():
    bad = GOOD_SIGNAL_RESPONSE.replace("status: shadow", "status: enforce")
    with pytest.raises(NewRuleError) as ei:
        _validate_draft(parse_response(bad))
    assert "shadow" in str(ei.value)


def test_validate_draft_depends_on_mismatch():
    bad = GOOD_POLICY_RESPONSE.replace(
        '  - sig.demo.ends_with_question',
        '  - sig.something.else',
    )
    with pytest.raises(NewRuleError) as ei:
        _validate_draft(parse_response(bad))
    assert "depends_on mismatch" in str(ei.value)


def test_validate_draft_policy_without_depends_on():
    bad = """\
=== FILE: rule.py ===
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy

@policy(id="pol.x.y")
def y(facts: FactBag):
    return None
=== FILE: meta.yaml ===
id: pol.x.y
kind: policy
owner: lxs
status: shadow
fpr_bound: 0.01
description: x
"""
    with pytest.raises(NewRuleError) as ei:
        _validate_draft(parse_response(bad))
    assert "depends_on" in str(ei.value)


def test_rule_dir_for_signal(tmp_path):
    meta = RuleMeta(
        id="sig.assistant.ends_with_question",
        kind="signal",
        owner="lxs",
        status="shadow",
        fpr_bound=0.0,
        description="x",
    )
    assert _rule_dir_for(meta, tmp_path) == (
        tmp_path / "signals" / "assistant_ends_with_question"
    )


def test_rule_dir_for_policy(tmp_path):
    meta = RuleMeta(
        id="pol.format.empty",
        kind="policy",
        owner="lxs",
        status="shadow",
        fpr_bound=0.01,
        description="x",
        depends_on=["sig.x"],
    )
    assert _rule_dir_for(meta, tmp_path) == (
        tmp_path / "policies" / "format_empty"
    )


# --- orchestrator with a fake client ----------------------------------------


class _ScriptedClient:
    """Replay scripted LLM responses, recording prompts for assertions."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def chat(self, *, system, user, temperature=0.0, max_tokens=None):
        self.calls.append((system, user))
        if not self._responses:
            raise AssertionError("more LLM calls than scripted responses")
        return LLMResponse(text=self._responses.pop(0), model="fake")


def test_draft_new_rule_success_first_try(tmp_path):
    client = _ScriptedClient([GOOD_SIGNAL_RESPONSE])
    result = draft_new_rule(
        intent="end with question",
        client=client,
        owner="lxs",
        rules_root=tmp_path,
    )
    assert result.attempts == 1
    assert result.rule_id == "sig.demo.ends_with_question"
    assert (result.rule_dir / "rule.py").is_file()
    assert (result.rule_dir / "meta.yaml").is_file()
    assert (result.rule_dir / "fixtures" / "pos").is_dir()
    assert (result.rule_dir / "fixtures" / "neg").is_dir()


def test_draft_new_rule_recovers_with_retry(tmp_path):
    bad = GOOD_SIGNAL_RESPONSE.replace("status: shadow", "status: enforce")
    client = _ScriptedClient([bad, GOOD_SIGNAL_RESPONSE])
    result = draft_new_rule(
        intent="x",
        client=client,
        owner="lxs",
        rules_root=tmp_path,
        max_retries=2,
    )
    assert result.attempts == 2
    # Retry prompt should include the previous error.
    assert "REJECTED" in client.calls[1][1]


def test_draft_new_rule_exhausts_retries(tmp_path):
    bad = GOOD_SIGNAL_RESPONSE.replace("status: shadow", "status: enforce")
    client = _ScriptedClient([bad, bad, bad])
    with pytest.raises(NewRuleError) as ei:
        draft_new_rule(
            intent="x",
            client=client,
            owner="lxs",
            rules_root=tmp_path,
            max_retries=3,
        )
    assert "exhausted" in str(ei.value)


def test_draft_new_rule_refuses_overwrite(tmp_path):
    client = _ScriptedClient([GOOD_SIGNAL_RESPONSE, GOOD_SIGNAL_RESPONSE])
    draft_new_rule(
        intent="x",
        client=client,
        owner="lxs",
        rules_root=tmp_path,
    )
    # second attempt with same rule should refuse — even via the retry loop,
    # the write step raises NewRuleError, which retry catches; eventually
    # exhausts.
    with pytest.raises(NewRuleError):
        draft_new_rule(
            intent="x",
            client=_ScriptedClient([GOOD_SIGNAL_RESPONSE]),
            owner="lxs",
            rules_root=tmp_path,
            max_retries=1,
        )
