from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str | None = None
    excerpt: str | None = None
    extras: dict[str, Any] = {}

    @field_validator("excerpt")
    @classmethod
    def _truncate(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v[:200]


class Reject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    evidence: Evidence | None = None


class SampleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: str
    verdict: Literal["pass", "reject"]
    facts_hash: str
    reject_codes: list[str] = []
    evidences: list[Evidence] = []
    errors: list[dict] = []
