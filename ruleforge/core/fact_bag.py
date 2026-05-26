from __future__ import annotations

import hashlib
import json
from typing import Any, Iterator, Mapping


class FactBag(Mapping[str, Any]):
    """Frozen, read-only mapping of signal_id -> value, plus per-signal versions."""

    __slots__ = ("_values", "_signal_versions")

    def __init__(self, values: Mapping[str, Any],
                 signal_versions: Mapping[str, str]) -> None:
        missing = set(values) - set(signal_versions)
        if missing:
            raise ValueError(f"signal_versions missing keys: {sorted(missing)}")
        object.__setattr__(self, "_values", dict(values))
        object.__setattr__(self, "_signal_versions", dict(signal_versions))

    def __getitem__(self, key: str) -> Any:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __setitem__(self, key: str, value: Any) -> None:
        raise TypeError("FactBag is frozen")

    def has(self, key: str) -> bool:
        return key in self._values

    def signal_version(self, key: str) -> str:
        return self._signal_versions[key]

    def content_hash(self) -> str:
        payload = {
            "values": self._values,
            "versions": self._signal_versions,
        }
        blob = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                          default=str).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()
