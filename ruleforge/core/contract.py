from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from ruleforge.core.meta import load_meta_yaml
from ruleforge.core.sample import Sample


@dataclass(frozen=True)
class FixtureCase:
    rule_id: str
    kind: str  # "signal" | "policy"
    label: str  # "pos" | "neg"
    path: Path
    sample: Sample


def min_pos_fixtures(kind: str) -> int:
    env = f"RULEFORGE_MIN_POS_FIXTURES_{kind.upper()}"
    return int(
        os.environ.get(env, os.environ.get("RULEFORGE_MIN_POS_FIXTURES", "3"))
    )


def min_neg_fixtures(kind: str) -> int:
    env = f"RULEFORGE_MIN_NEG_FIXTURES_{kind.upper()}"
    return int(
        os.environ.get(env, os.environ.get("RULEFORGE_MIN_NEG_FIXTURES", "3"))
    )


def discover_fixtures(rules_root: Path) -> list[FixtureCase]:
    rules_root = Path(rules_root)
    cases: list[FixtureCase] = []
    for kind_name in ("signals", "policies"):
        kind_dir = rules_root / kind_name
        if not kind_dir.is_dir():
            continue
        kind = "signal" if kind_name == "signals" else "policy"
        for rule_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
            meta_yaml = rule_dir / "meta.yaml"
            if not meta_yaml.exists():
                continue
            fx_dir = rule_dir / "fixtures"
            if not fx_dir.is_dir():
                continue
            meta = load_meta_yaml(meta_yaml)
            for label in ("pos", "neg"):
                label_dir = fx_dir / label
                if not label_dir.is_dir():
                    continue
                for jf in sorted(label_dir.glob("*.json")):
                    data = json.loads(jf.read_text(encoding="utf-8"))
                    sample = Sample.model_validate(data)
                    cases.append(
                        FixtureCase(
                            rule_id=meta.id,
                            kind=kind,
                            label=label,
                            path=jf,
                            sample=sample,
                        )
                    )
    return cases


def count_by_rule(cases: Iterable[FixtureCase]) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    for c in cases:
        key = (c.rule_id, c.label)
        out[key] = out.get(key, 0) + 1
    return out
