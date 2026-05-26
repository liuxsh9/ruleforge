"""Streaming reader for JSONL/JSONL.gz sample shards.

Yields parsed ``Sample`` objects or ``ParseError`` records — never raises
on malformed lines, so callers can process partial corpora.
"""
from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from pydantic import ValidationError

from ruleforge.core.sample import Sample


@dataclass(frozen=True)
class ParseError:
    """Captures a line that failed JSON decode or schema validation."""

    source_path: Path
    line_no: int
    raw: str
    error: str


def _open_shard(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def iter_shards(
    input_dir: Path | str,
    status_filter: str | None = None,
) -> Iterator[tuple[Sample | ParseError, Path, int]]:
    """Iterate every ``*.jsonl`` / ``*.jsonl.gz`` under ``input_dir`` (recursive).

    Yields ``(Sample | ParseError, source_path, line_no)`` for each non-empty
    line. Parse failures are isolated — iteration continues past bad lines.

    ``status_filter`` is reserved for downstream stages that tag samples with
    a status; currently accepted but not applied here.
    """
    root = Path(input_dir)
    shards = sorted(
        {*root.rglob("*.jsonl"), *root.rglob("*.jsonl.gz")}
    )
    for shard in shards:
        with _open_shard(shard) as fh:
            for ln, raw in enumerate(fh, start=1):
                raw = raw.rstrip("\n")
                if not raw.strip():
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as exc:
                    yield ParseError(shard, ln, raw, f"json: {exc}"), shard, ln
                    continue
                try:
                    sample = Sample.model_validate(data)
                except ValidationError as exc:
                    yield ParseError(shard, ln, raw, f"schema: {exc}"), shard, ln
                    continue
                yield sample, shard, ln
