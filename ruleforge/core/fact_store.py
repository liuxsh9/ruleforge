from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import polars as pl

from ruleforge.core.fact_bag import FactBag
from ruleforge.core.verdict import SampleResult


class FactStore:
    """Accumulates per-sample verdicts and per-hit facts, writes Parquet on close."""

    def __init__(self, run_dir: Path | str) -> None:
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._verdicts: list[dict] = []
        self._facts: list[dict] = []
        self._hits: Counter[str] = Counter()
        self._sample_hits: dict[str, set[str]] = {}

    def record(self, result: SampleResult, facts: FactBag) -> None:
        self._verdicts.append({
            "sample_id": result.sample_id,
            "verdict": result.verdict,
            "facts_hash": result.facts_hash,
            "reject_codes": json.dumps(result.reject_codes),
            "evidences": json.dumps([e.model_dump() for e in result.evidences]),
        })
        sid = result.sample_id
        seen = self._sample_hits.setdefault(sid, set())
        for sig_id, value in facts.items():
            if value is None:
                continue
            self._facts.append({
                "sample_id": sid,
                "signal_id": sig_id,
                "value_json": json.dumps(value, ensure_ascii=False, default=str),
                "signal_version": facts.signal_version(sig_id),
            })
            truthy = bool(value) if not isinstance(value, bool) else value
            if truthy and sig_id not in seen:
                self._hits[sig_id] += 1
                seen.add(sig_id)
        for code in result.reject_codes:
            if code not in seen:
                self._hits[code] += 1
                seen.add(code)

    def close(self) -> None:
        if self._verdicts:
            pl.DataFrame(self._verdicts).write_parquet(
                self.run_dir / "verdicts.parquet"
            )
        if self._facts:
            pl.DataFrame(self._facts).write_parquet(
                self.run_dir / "facts.parquet"
            )
        (self.run_dir / "hit_counts.json").write_text(
            json.dumps(dict(self._hits), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
