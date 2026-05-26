import pytest
from ruleforge.core.sample import Sample


def _make(messages, meta=None):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": meta if meta is not None else {"language": "zh"},
        "messages": messages,
    })


def test_parses_minimal_sample():
    s = _make([{"role": "user", "content": "hi"}])
    assert s.messages[0].role == "user"
    assert s.meta_info.language == "zh"


def test_extra_fields_allowed_on_meta_info():
    s = Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "en", "wildly_new_field": {"x": 1}},
        "messages": [{"role": "user", "content": "a"}],
    })
    assert s.meta_info.model_extra == {"wildly_new_field": {"x": 1}}


def test_extra_fields_allowed_on_message():
    s = Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {},
        "messages": [{"role": "assistant", "content": "ok",
                      "weight": 1, "future_flag": True}],
    })
    assert s.messages[0].model_extra == {"future_flag": True}


def test_last_assistant_content_returns_last_assistant():
    s = _make([
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
        {"role": "assistant", "content": "a2"},
    ])
    assert s.last_assistant_content() == "a2"


def test_last_assistant_content_ignores_tool_messages():
    s = _make([
        {"role": "user", "content": "q"},
        {"role": "assistant", "content": "thinking"},
        {"role": "tool", "content": "tool-output", "tool_call_id": "t1"},
    ])
    assert s.last_assistant_content() == "thinking"


def test_last_assistant_content_none_when_missing():
    s = _make([{"role": "user", "content": "q"}])
    assert s.last_assistant_content() is None


def test_last_user_content_returns_last_user():
    s = _make([
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "q2"},
    ])
    assert s.last_user_content() == "q2"


def test_user_and_assistant_messages_filters():
    s = _make([
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "u1"},
        {"role": "assistant", "content": "a1"},
        {"role": "user", "content": "u2"},
        {"role": "tool", "content": "t", "tool_call_id": "x"},
        {"role": "assistant", "content": "a2"},
    ])
    assert [m.content for m in s.user_messages()] == ["u1", "u2"]
    assert [m.content for m in s.assistant_messages()] == ["a1", "a2"]


def test_declared_language():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    assert s.declared_language() == "zh"
    s2 = _make([{"role": "user", "content": "x"}], meta={})
    assert s2.declared_language() is None


def test_sample_id_prefers_meta_data_id():
    s = _make(
        [{"role": "user", "content": "x"}],
        meta={"language": "zh",
              "unique_info": {"data_id": "sha256:v1:abc123"}},
    )
    assert s.sample_id() == "sha256:v1:abc123"


def test_sample_id_fallback_to_source_and_line():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    assert s.sample_id("shard/a.jsonl", 42) == "shard/a.jsonl:42"


def test_sample_id_raises_without_fallback_when_missing():
    s = _make([{"role": "user", "content": "x"}], meta={"language": "zh"})
    with pytest.raises(ValueError):
        s.sample_id()
