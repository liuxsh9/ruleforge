from __future__ import annotations

import importlib
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path

from ruleforge.core.errors import RuleSpecError
from ruleforge.core.meta import RuleMeta, load_meta_yaml
from ruleforge.core.registry import (
    PolicyEntry,
    SignalEntry,
    clear_registry,
    registered_policies,
    registered_signals,
)


@dataclass(frozen=True)
class LoadedRules:
    signals: dict[str, SignalEntry]
    policies: dict[str, PolicyEntry]
    meta_index: dict[str, RuleMeta]


def _package_module_name(rule_py: Path) -> str | None:
    """If rule_py lives under a package importable as
    'ruleforge.rules.<kind>.<slug>.rule', return that dotted name; else None.
    """
    parts = rule_py.with_suffix("").parts
    # find the inner 'ruleforge' that is the package root (followed by 'rules')
    for i in range(len(parts) - 1, -1, -1):
        if (
            parts[i] == "ruleforge"
            and i + 4 < len(parts)
            and parts[i + 1] == "rules"
            and parts[i + 2] in ("signals", "policies")
            and parts[-1] == "rule"
        ):
            return ".".join(parts[i:])
    return None


def _import_rule_file(rule_py: Path) -> None:
    pkg_name = _package_module_name(rule_py)
    if pkg_name is not None:
        if pkg_name in sys.modules:
            return
        importlib.import_module(pkg_name)
        return
    mod_name = f"_rf_rules_{rule_py.parent.name}_{abs(hash(str(rule_py)))}"
    spec = importlib.util.spec_from_file_location(mod_name, rule_py)
    if spec is None or spec.loader is None:
        raise RuleSpecError(f"cannot load rule module: {rule_py}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)


def _evict_rule_modules() -> None:
    """Remove cached ruleforge.rules.* rule modules so decorators rerun."""
    # NB: we intentionally do NOT evict shared helpers under
    # ruleforge.rules._lib.* — those are imported at module-eval time by
    # rule.py files, and the already-loaded rule modules still hold
    # references to their symbols. Evicting _lib would leave the live
    # rule modules pointing at orphaned classes/functions and corrupt
    # any subsequent isinstance / identity checks against them.
    stale = [
        name for name in list(sys.modules)
        if name.startswith("ruleforge.rules.signals.")
        or name.startswith("ruleforge.rules.policies.")
    ]
    for name in stale:
        del sys.modules[name]


def load_rules_from_dir(root: Path | str) -> LoadedRules:
    root = Path(root)
    clear_registry()
    _evict_rule_modules()

    meta_index: dict[str, RuleMeta] = {}
    seen_dirs: dict[str, Path] = {}

    for kind_dir_name in ("signals", "policies"):
        kind_dir = root / kind_dir_name
        if not kind_dir.is_dir():
            continue
        for rule_dir in sorted(p for p in kind_dir.iterdir() if p.is_dir()):
            rule_py = rule_dir / "rule.py"
            meta_yaml = rule_dir / "meta.yaml"
            if rule_py.exists() and not meta_yaml.exists():
                raise RuleSpecError(
                    f"{rule_dir}: missing meta.yaml beside rule.py"
                )
            if meta_yaml.exists() and not rule_py.exists():
                raise RuleSpecError(
                    f"{rule_dir}: meta.yaml without rule.py"
                )
            if not rule_py.exists():
                continue
            meta = load_meta_yaml(meta_yaml)
            meta_index[meta.id] = meta
            seen_dirs[meta.id] = rule_dir
            _import_rule_file(rule_py)

    sigs = registered_signals()
    pols = registered_policies()

    registered_ids = set(sigs) | set(pols)
    meta_ids = set(meta_index)

    only_in_code = registered_ids - meta_ids
    only_in_meta = meta_ids - registered_ids
    if only_in_code:
        raise RuleSpecError(
            f"id mismatch: registered rules without matching meta.yaml: "
            f"{sorted(only_in_code)}"
        )
    if only_in_meta:
        raise RuleSpecError(
            f"id mismatch: meta.yaml entries without @signal/@policy registration: "
            f"{sorted(only_in_meta)}"
        )

    for rid, meta in meta_index.items():
        if meta.kind == "signal" and rid not in sigs:
            raise RuleSpecError(
                f"{rid}: meta says signal but not registered as one"
            )
        if meta.kind == "policy" and rid not in pols:
            raise RuleSpecError(
                f"{rid}: meta says policy but not registered as one"
            )

    return LoadedRules(signals=sigs, policies=pols, meta_index=meta_index)
