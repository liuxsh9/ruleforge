from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["system", "user", "assistant", "tool"]


class ToolCall(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str | None = None
    type: str | None = None
    function: dict[str, Any] | None = None


class Message(BaseModel):
    model_config = ConfigDict(extra="allow")
    role: Role
    content: str | None = None
    reasoning_content: str | None = None
    weight: int | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] | None = None


class MetaInfo(BaseModel):
    model_config = ConfigDict(extra="allow")
    teacher: str | None = None
    query_source: str | None = None
    language: str | None = None
    category: str | None = None
    rounds: int | None = None
    unique_info: dict[str, Any] | None = None


class Sample(BaseModel):
    model_config = ConfigDict(extra="allow")
    version: str | None = None
    meta_info: MetaInfo = Field(default_factory=MetaInfo)
    messages: list[Message]
    tools: list[dict[str, Any]] | None = None

    def user_messages(self) -> list[Message]:
        return [m for m in self.messages if m.role == "user"]

    def assistant_messages(self) -> list[Message]:
        return [m for m in self.messages if m.role == "assistant"]

    def last_assistant(self) -> Message | None:
        for m in reversed(self.messages):
            if m.role == "assistant":
                return m
        return None

    def last_assistant_content(self) -> str | None:
        m = self.last_assistant()
        return None if m is None else m.content

    def last_user_content(self) -> str | None:
        for m in reversed(self.messages):
            if m.role == "user":
                return m.content
        return None

    def declared_language(self) -> str | None:
        return self.meta_info.language

    def sample_id(self, source_path: str | None = None,
                  line_no: int | None = None) -> str:
        ui = self.meta_info.unique_info or {}
        data_id = ui.get("data_id") if isinstance(ui, dict) else None
        if data_id:
            return data_id
        if source_path is not None and line_no is not None:
            return f"{source_path}:{line_no}"
        raise ValueError(
            "sample_id unavailable: no meta_info.unique_info.data_id "
            "and no (source_path, line_no) fallback provided"
        )
