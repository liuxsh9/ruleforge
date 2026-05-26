"""Thin OpenAI-compatible LLM client.

Environment configuration:
    RULEFORGE_LLM_BASE_URL  — e.g. https://api.openai.com/v1
    RULEFORGE_LLM_API_KEY   — bearer token
    RULEFORGE_LLM_MODEL     — model id, e.g. gpt-4o-mini
    RULEFORGE_LLM_TIMEOUT   — optional, seconds (default 120)

Defaults:
    temperature = 0   (deterministic by design — rule drafting is not creative)
    no streaming
    no function/tool calling

A protocol is exposed so unit tests can substitute a fake client.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol


class LLMError(RuntimeError):
    """Wraps any transport / API error so callers can `except LLMError`."""


@dataclass(frozen=True, slots=True)
class LLMResponse:
    text: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class LLMClient(Protocol):
    def chat(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> LLMResponse: ...


def env_client() -> LLMClient:
    """Build a client from RULEFORGE_LLM_* env vars."""
    base_url = os.environ.get("RULEFORGE_LLM_BASE_URL")
    api_key = os.environ.get("RULEFORGE_LLM_API_KEY")
    model = os.environ.get("RULEFORGE_LLM_MODEL")
    timeout = float(os.environ.get("RULEFORGE_LLM_TIMEOUT", "120"))
    missing = [
        n
        for n, v in (
            ("RULEFORGE_LLM_BASE_URL", base_url),
            ("RULEFORGE_LLM_API_KEY", api_key),
            ("RULEFORGE_LLM_MODEL", model),
        )
        if not v
    ]
    if missing:
        raise LLMError(f"missing required env vars: {missing}")
    # We checked above; help the type-checker.
    assert base_url and api_key and model
    return OpenAICompatibleClient(
        base_url=base_url, api_key=api_key, model=model, timeout=timeout
    )


class OpenAICompatibleClient:
    """OpenAI-compatible chat client.

    Works against:
        - OpenAI (api.openai.com/v1)
        - Any OpenAI-compatible server (vLLM, ollama, deepseek, qwen, etc.)
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 120.0,
    ) -> None:
        try:
            from openai import OpenAI  # imported lazily to keep core deps light
        except ImportError as e:
            raise LLMError(
                "openai package not installed; `pip install 'ruleforge[llm]'`"
            ) from e
        self._client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout)
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    def chat(
        self,
        *,
        system: str,
        user: str,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
        except Exception as e:  # noqa: BLE001 — wrap any transport/API error
            raise LLMError(f"chat call failed: {e}") from e

        choices = getattr(resp, "choices", None) or []
        if not choices:
            raise LLMError("chat response had no choices")
        msg = choices[0].message
        text = (getattr(msg, "content", None) or "").strip()
        if not text:
            raise LLMError("chat response had empty content")
        usage = getattr(resp, "usage", None)
        return LLMResponse(
            text=text,
            model=self._model,
            prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
            completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
        )
