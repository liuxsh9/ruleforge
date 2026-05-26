from __future__ import annotations

import pytest

from ruleforge.core.llm import LLMError, LLMResponse, env_client


def test_env_client_missing_vars(monkeypatch):
    for var in (
        "RULEFORGE_LLM_BASE_URL",
        "RULEFORGE_LLM_API_KEY",
        "RULEFORGE_LLM_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(LLMError) as ei:
        env_client()
    assert "RULEFORGE_LLM_BASE_URL" in str(ei.value)


def test_env_client_partial_vars(monkeypatch):
    monkeypatch.setenv("RULEFORGE_LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("RULEFORGE_LLM_API_KEY", "sk-x")
    monkeypatch.delenv("RULEFORGE_LLM_MODEL", raising=False)
    with pytest.raises(LLMError) as ei:
        env_client()
    assert "RULEFORGE_LLM_MODEL" in str(ei.value)


def test_llmresponse_dataclass():
    r = LLMResponse(text="hi", model="m")
    assert r.text == "hi"
    assert r.model == "m"
    assert r.prompt_tokens is None


class _FakeChoiceMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content):
        self.message = _FakeChoiceMessage(content)


class _FakeUsage:
    prompt_tokens = 7
    completion_tokens = 11


class _FakeResp:
    def __init__(self, content):
        self.choices = [_FakeChoice(content)]
        self.usage = _FakeUsage()


class _FakeCompletions:
    def __init__(self, content):
        self._content = content
        self.last_kwargs = None

    def create(self, **kwargs):
        self.last_kwargs = kwargs
        return _FakeResp(self._content)


class _FakeChat:
    def __init__(self, content):
        self.completions = _FakeCompletions(content)


class _FakeOpenAI:
    def __init__(self, content):
        self.chat = _FakeChat(content)


def test_openai_compatible_client_happy_path(monkeypatch):
    """End-to-end client test with a fake openai.OpenAI."""
    import openai

    monkeypatch.setattr(
        openai, "OpenAI", lambda **kw: _FakeOpenAI("hello world")
    )
    from ruleforge.core.llm import OpenAICompatibleClient

    c = OpenAICompatibleClient(
        base_url="https://x/v1", api_key="k", model="m1"
    )
    resp = c.chat(system="be terse", user="hi")
    assert resp.text == "hello world"
    assert resp.model == "m1"
    assert resp.prompt_tokens == 7
    assert resp.completion_tokens == 11
    sent = c._client.chat.completions.last_kwargs
    assert sent["model"] == "m1"
    assert sent["temperature"] == 0.0
    assert sent["messages"][0] == {"role": "system", "content": "be terse"}
    assert sent["messages"][1] == {"role": "user", "content": "hi"}


def test_openai_compatible_client_empty_content(monkeypatch):
    import openai

    monkeypatch.setattr(openai, "OpenAI", lambda **kw: _FakeOpenAI(""))
    from ruleforge.core.llm import OpenAICompatibleClient

    c = OpenAICompatibleClient(base_url="x", api_key="k", model="m")
    with pytest.raises(LLMError):
        c.chat(system="s", user="u")


def test_openai_compatible_client_transport_error(monkeypatch):
    import openai

    class _Boom:
        chat = type("X", (), {"completions": type("Y", (), {"create": lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("nope"))})()})()

    monkeypatch.setattr(openai, "OpenAI", lambda **kw: _Boom())
    from ruleforge.core.llm import OpenAICompatibleClient

    c = OpenAICompatibleClient(base_url="x", api_key="k", model="m")
    with pytest.raises(LLMError) as ei:
        c.chat(system="s", user="u")
    assert "nope" in str(ei.value)
