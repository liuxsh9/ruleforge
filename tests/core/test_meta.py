import textwrap
import pytest
from ruleforge.core.meta import RuleMeta, load_meta_yaml, Kind, Status


def _write(tmp_path, text):
    p = tmp_path / "meta.yaml"
    p.write_text(textwrap.dedent(text), encoding="utf-8")
    return p


def test_parses_signal_meta(tmp_path):
    p = _write(tmp_path, """
        id: sig.assistant.surrounding_ws
        kind: signal
        owner: lxs
        status: shadow
        fpr_bound: 0.0
        description: trailing/leading whitespace in assistant content
    """)
    m = load_meta_yaml(p)
    assert m.id == "sig.assistant.surrounding_ws"
    assert m.kind == "signal"
    assert m.status == "shadow"
    assert m.fpr_bound == 0.0
    assert m.depends_on == []


def test_parses_policy_meta_with_deps(tmp_path):
    p = _write(tmp_path, """
        id: pol.lang.zh_user_en_assistant
        kind: policy
        owner: lxs
        status: shadow
        fpr_bound: 0.01
        depends_on:
          - sig.lang.user_final_is_zh
          - sig.lang.assistant_final_is_en
          - sig.user.asked_english_reply
        description: user asks in zh but assistant replies in en
    """)
    m = load_meta_yaml(p)
    assert m.kind == "policy"
    assert m.fpr_bound == 0.01
    assert len(m.depends_on) == 3


def test_invalid_status_rejected(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: unknown_status
        fpr_bound: 0.0
        description: x
    """)
    with pytest.raises(Exception):
        load_meta_yaml(p)


def test_missing_required_field_rejected(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        status: shadow
        fpr_bound: 0.0
    """)
    with pytest.raises(Exception):
        load_meta_yaml(p)


def test_deprecated_requires_reason(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: deprecated
        fpr_bound: 0.0
        description: x
    """)
    with pytest.raises(ValueError, match="deprecated_reason"):
        load_meta_yaml(p)


def test_deprecated_with_reason_ok(tmp_path):
    p = _write(tmp_path, """
        id: sig.x
        kind: signal
        owner: lxs
        status: deprecated
        deprecated_reason: superseded by sig.y
        fpr_bound: 0.0
        description: x
    """)
    m = load_meta_yaml(p)
    assert m.status == "deprecated"
    assert m.deprecated_reason == "superseded by sig.y"
