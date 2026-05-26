from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

Kind = Literal["signal", "policy"]
Status = Literal["draft", "shadow", "enforce", "deprecated"]


class RuleMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    kind: Kind
    owner: str
    status: Status
    fpr_bound: float
    description: str
    depends_on: list[str] = []
    deprecated_reason: str | None = None

    @model_validator(mode="after")
    def _require_reason_if_deprecated(self) -> "RuleMeta":
        if self.status == "deprecated" and not self.deprecated_reason:
            raise ValueError(
                "deprecated_reason is required when status=deprecated"
            )
        return self


def load_meta_yaml(path: Path | str) -> RuleMeta:
    p = Path(path)
    with p.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return RuleMeta.model_validate(raw)
