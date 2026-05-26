from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from ruleforge.core.errors import DependencyError
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.meta import RuleMeta, Status
from ruleforge.core.registry import (
    PolicyEntry,
    SignalEntry,
    registered_policies,
    registered_signals,
)
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Evidence, Reject, SampleResult

Mode = Literal["enforce_only", "shadow_inclusive"]
_ACTIVE_FOR_ENFORCE: set[Status] = {"enforce"}
_ACTIVE_FOR_SHADOW: set[Status] = {"shadow", "enforce"}


@dataclass(frozen=True)
class _BoundSignal:
    entry: SignalEntry
    meta: RuleMeta


@dataclass(frozen=True)
class _BoundPolicy:
    entry: PolicyEntry
    meta: RuleMeta


@dataclass
class RuleSet:
    signals: dict[str, _BoundSignal]
    policies: dict[str, _BoundPolicy]

    @classmethod
    def from_registry(
        cls,
        meta_index: dict[str, RuleMeta],
        policy_whitelist: set[str] | None = None,
    ) -> "RuleSet":
        signals: dict[str, _BoundSignal] = {}
        policies: dict[str, _BoundPolicy] = {}
        sig_entries = registered_signals()
        pol_entries = registered_policies()
        for sid, entry in sig_entries.items():
            meta = meta_index.get(sid)
            if meta is None:
                meta = RuleMeta(
                    id=sid, kind="signal", owner="?", status="enforce",
                    fpr_bound=0.0, description="(no meta)",
                    depends_on=list(entry.depends_on),
                )
            signals[sid] = _BoundSignal(entry=entry, meta=meta)
        for pid, entry in pol_entries.items():
            if policy_whitelist is not None and pid not in policy_whitelist:
                continue
            meta = meta_index.get(pid)
            if meta is None:
                meta = RuleMeta(
                    id=pid, kind="policy", owner="?", status="enforce",
                    fpr_bound=0.0, description="(no meta)",
                    depends_on=list(entry.depends_on),
                )
            policies[pid] = _BoundPolicy(entry=entry, meta=meta)

        # validate dependency closure
        for pid, bp in policies.items():
            for dep in bp.entry.depends_on:
                if dep not in signals:
                    raise DependencyError(
                        f"policy {pid!r} depends on missing signal {dep!r}"
                    )
                if signals[dep].meta.status == "deprecated":
                    raise DependencyError(
                        f"policy {pid!r} depends on deprecated signal {dep!r}"
                    )
        return cls(signals=signals, policies=policies)


class Engine:
    def __init__(self, ruleset: RuleSet, mode: Mode = "enforce_only") -> None:
        self.ruleset = ruleset
        self.mode = mode
        self._last_facts: FactBag | None = None
        self._active_statuses = (
            _ACTIVE_FOR_SHADOW if mode == "shadow_inclusive"
            else _ACTIVE_FOR_ENFORCE
        )
        self._active_policies: list[_BoundPolicy] = [
            bp for bp in ruleset.policies.values()
            if bp.meta.status in self._active_statuses
        ]
        needed: set[str] = set()
        for bp in self._active_policies:
            needed.update(bp.entry.depends_on)
        if mode == "shadow_inclusive":
            needed.update(
                sid for sid, bs in ruleset.signals.items()
                if bs.meta.status in _ACTIVE_FOR_SHADOW
            )
        self._signal_closure: set[str] = needed

    def run(
        self,
        sample: Sample,
        *,
        source_path: str | None = None,
        line_no: int | None = None,
    ) -> SampleResult:
        sid = sample.sample_id(source_path, line_no)
        values: dict[str, Any] = {}
        versions: dict[str, str] = {}
        errors: list[dict[str, Any]] = []
        for sig_id in self._signal_closure:
            bs = self.ruleset.signals[sig_id]
            try:
                values[sig_id] = bs.entry.fn(sample)
                versions[sig_id] = bs.entry.version
            except Exception as e:  # signal isolation
                errors.append({
                    "rule_id": sig_id, "stage": "signal", "error": repr(e),
                })
        facts = FactBag(values, versions)

        reject_codes: list[str] = []
        evidences: list[Evidence] = []
        for bp in self._active_policies:
            if any(dep not in values for dep in bp.entry.depends_on):
                continue
            try:
                out = bp.entry.fn(facts)
            except Exception as e:
                errors.append({
                    "rule_id": bp.entry.id, "stage": "policy",
                    "error": repr(e),
                })
                continue
            if out is None:
                continue
            if not isinstance(out, Reject):
                errors.append({
                    "rule_id": bp.entry.id, "stage": "policy",
                    "error": f"non-Reject return: {type(out).__name__}",
                })
                continue
            reject_codes.append(out.code)
            if out.evidence is not None:
                evidences.append(out.evidence)

        verdict = "reject" if reject_codes else "pass"
        self._last_facts = facts
        return SampleResult(
            sample_id=sid,
            verdict=verdict,
            facts_hash=facts.content_hash(),
            reject_codes=reject_codes,
            evidences=evidences,
            errors=errors,
        )

    def last_facts(self) -> FactBag:
        if self._last_facts is None:
            raise RuntimeError("Engine.run() has not been called yet")
        return self._last_facts
