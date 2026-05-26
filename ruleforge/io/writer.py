from __future__ import annotations

import json
from pathlib import Path
from typing import TextIO

from ruleforge.core.sample import Sample
from ruleforge.core.verdict import SampleResult
from ruleforge.io.reader import ParseError


class RunWriter:
    """Routes samples to passed/rejected/errors shard buckets; tracks done shards."""

    def __init__(self, run_dir: Path | str, *, dry_run: bool = False) -> None:
        self.run_dir = Path(run_dir)
        self.dry_run = dry_run
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._passed: dict[str, TextIO] = {}
        self._rejected: dict[str, TextIO] = {}
        self._errors: dict[str, TextIO] = {}
        self._done_shards: set[str] = set()

    def _open(self, bucket: str, shard_name: str) -> TextIO:
        cache = {"passed": self._passed, "rejected": self._rejected,
                 "errors": self._errors}[bucket]
        if shard_name in cache:
            return cache[shard_name]
        out_dir = self.run_dir / bucket
        out_dir.mkdir(parents=True, exist_ok=True)
        fh = (out_dir / shard_name).open("a", encoding="utf-8")
        cache[shard_name] = fh
        return fh

    def emit(self, sample: Sample, shard: Path, result: SampleResult) -> None:
        if self.dry_run:
            return
        obj = sample.model_dump(mode="json", exclude_none=False)
        if result.verdict == "reject":
            obj["_reject_codes"] = result.reject_codes
            obj["_evidences"] = [e.model_dump() for e in result.evidences]
            fh = self._open("rejected", shard.name)
        else:
            fh = self._open("passed", shard.name)
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def emit_error(self, err: ParseError) -> None:
        fh = self._open("errors", err.source_path.name)
        fh.write(json.dumps({
            "source_path": str(err.source_path),
            "line_no": err.line_no,
            "error": err.error,
            "raw": err.raw[:500],
        }, ensure_ascii=False) + "\n")

    def mark_shard_done(self, shard: Path) -> None:
        self._done_shards.add(shard.name)

    def close(self) -> None:
        for cache in (self._passed, self._rejected, self._errors):
            for fh in cache.values():
                fh.close()
        (self.run_dir / "done.txt").write_text(
            "\n".join(sorted(self._done_shards)) + ("\n" if self._done_shards else ""),
            encoding="utf-8",
        )
