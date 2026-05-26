from __future__ import annotations

import hashlib
import inspect
from dataclasses import dataclass
from typing import Any, Callable

from ruleforge.core.errors import RuleConflict, RuleSpecError
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Reject

SignalFn = Callable[[Sample], Any]
PolicyFn = Callable[[FactBag], Reject | None]


@dataclass(frozen=True)
class SignalEntry:
    id: str
    fn: SignalFn
    depends_on: tuple[str, ...]
    version: str  # sha256 of source


@dataclass(frozen=True)
class PolicyEntry:
    id: str
    fn: PolicyFn
    depends_on: tuple[str, ...]
    version: str


class _Registry:
    def __init__(self) -> None:
        self.signals: dict[str, SignalEntry] = {}
        self.policies: dict[str, PolicyEntry] = {}

    def clear(self) -> None:
        self.signals.clear()
        self.policies.clear()


_GLOBAL = _Registry()


def Registry() -> _Registry:  # accessor used by engine/loader
    return _GLOBAL


def clear_registry() -> None:
    _GLOBAL.clear()


def registered_signals() -> dict[str, SignalEntry]:
    return dict(_GLOBAL.signals)


def registered_policies() -> dict[str, PolicyEntry]:
    return dict(_GLOBAL.policies)


def _source_hash(fn: Callable[..., Any]) -> str:
    try:
        src = inspect.getsource(fn)
    except (OSError, TypeError):
        src = repr(fn)
    return hashlib.sha256(src.encode("utf-8")).hexdigest()


def signal(*, id: str, depends_on: list[str] | None = None) -> Callable[[SignalFn], SignalFn]:
    if not id.startswith("sig."):
        raise RuleSpecError(f"signal id must start with 'sig.': {id!r}")
    deps = tuple(depends_on or ())

    def deco(fn: SignalFn) -> SignalFn:
        if id in _GLOBAL.signals:
            raise RuleConflict(f"signal id already registered: {id}")
        _GLOBAL.signals[id] = SignalEntry(
            id=id, fn=fn, depends_on=deps, version=_source_hash(fn),
        )
        return fn

    return deco


def policy(*, id: str, depends_on: list[str] | None = None) -> Callable[[PolicyFn], PolicyFn]:
    if not id.startswith("pol."):
        raise RuleSpecError(f"policy id must start with 'pol.': {id!r}")
    deps = tuple(depends_on or ())

    def deco(fn: PolicyFn) -> PolicyFn:
        if id in _GLOBAL.policies:
            raise RuleConflict(f"policy id already registered: {id}")
        _GLOBAL.policies[id] = PolicyEntry(
            id=id, fn=fn, depends_on=deps, version=_source_hash(fn),
        )
        return fn

    return deco
