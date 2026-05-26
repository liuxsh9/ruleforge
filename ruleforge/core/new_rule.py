"""`ruleforge new-rule` orchestrator.

Pipeline:
    1. Load prompt template (versioned).
    2. Call LLM with user's intent.
    3. Parse the response into rule.py + meta.yaml blocks.
    4. Run the AST sandbox on rule.py; load meta via Pydantic.
    5. Cross-check (ids match, kind matches, status=shadow).
    6. On failure with retries remaining: feed errors back to the LLM.
    7. On success: write to disk under rules/<area>/<slug>/.
    8. On exhaustion: dump the last draft + errors so the human can take over.

Pure orchestrator — does not implement the LLM transport (uses LLMClient
protocol from ruleforge.core.llm) and does not implement validation
(uses ruleforge.core.ast_sandbox + ruleforge.core.meta).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from ruleforge.core.ast_sandbox import validate_rule_source
from ruleforge.core.llm import LLMClient
from ruleforge.core.llm_prompts import read_prompt
from ruleforge.core.meta import RuleMeta

PROMPT_VERSION = "new_rule_v1"
DEFAULT_MAX_RETRIES = 3


class NewRuleError(RuntimeError):
    """Raised when the orchestrator cannot produce a valid draft."""


@dataclass(frozen=True, slots=True)
class DraftFiles:
    rule_py: str
    meta_yaml: str


@dataclass(frozen=True, slots=True)
class NewRuleResult:
    rule_id: str
    kind: str  # 'signal' | 'policy'
    rule_dir: Path
    attempts: int
    transcript: tuple[str, ...]  # one string per LLM round, for audit


_BLOCK_RE = re.compile(
    r"^===\s*FILE:\s*(?P<name>[A-Za-z0-9_.\-/]+)\s*===\s*\n(?P<body>.*?)(?=^===\s*FILE:|\Z)",
    re.MULTILINE | re.DOTALL,
)


def parse_response(text: str) -> DraftFiles:
    """Parse '=== FILE: rule.py ===\\n...\\n=== FILE: meta.yaml ===\\n...' blocks."""
    blocks: dict[str, str] = {}
    for m in _BLOCK_RE.finditer(text):
        blocks[m.group("name").strip()] = m.group("body").strip("\n")
    missing = [f for f in ("rule.py", "meta.yaml") if f not in blocks]
    if missing:
        raise NewRuleError(
            f"LLM response missing file blocks: {missing}. "
            "Expected '=== FILE: rule.py ===' and '=== FILE: meta.yaml ==='."
        )
    return DraftFiles(rule_py=blocks["rule.py"], meta_yaml=blocks["meta.yaml"])


def _validate_draft(draft: DraftFiles) -> tuple[RuleMeta, str]:
    """Run AST + meta validation. Returns (RuleMeta, kind) or raises NewRuleError."""
    ast_result = validate_rule_source(draft.rule_py, filename="rule.py")
    errors: list[str] = list(ast_result.errors)

    meta: RuleMeta | None = None
    try:
        meta_raw = yaml.safe_load(draft.meta_yaml)
        meta = RuleMeta.model_validate(meta_raw)
    except Exception as e:  # noqa: BLE001 — yaml + pydantic errors both relevant
        errors.append(f"meta.yaml invalid: {e}")

    # Cross-checks.
    if ast_result.ok and meta is not None:
        if meta.id != ast_result.rule_id:
            errors.append(
                f"id mismatch: decorator id={ast_result.rule_id!r} vs "
                f"meta.yaml id={meta.id!r}"
            )
        if meta.kind != ast_result.kind:
            errors.append(
                f"kind mismatch: decorator implies {ast_result.kind!r} but "
                f"meta.yaml kind={meta.kind!r}"
            )
        if meta.status != "shadow":
            errors.append(
                f"new rules must have status=shadow, got status={meta.status!r}"
            )
        if meta.kind == "policy" and not meta.depends_on:
            errors.append("policy must declare depends_on")
        ast_deps = set(ast_result.depends_on)
        meta_deps = set(meta.depends_on)
        if ast_deps != meta_deps:
            errors.append(
                f"depends_on mismatch: decorator={sorted(ast_deps)} vs "
                f"meta.yaml={sorted(meta_deps)}"
            )

    if errors:
        raise NewRuleError(
            "draft validation failed:\n  - " + "\n  - ".join(errors)
        )
    assert meta is not None and ast_result.kind is not None
    return meta, ast_result.kind


def _rule_dir_for(meta: RuleMeta, rules_root: Path) -> Path:
    """E.g. id=sig.assistant.ends_with_question →
        rules_root/signals/assistant_ends_with_question/"""
    parts = meta.id.split(".")
    if len(parts) < 2:
        raise NewRuleError(f"rule id {meta.id!r} missing dotted segments")
    bucket = "signals" if meta.kind == "signal" else "policies"
    slug = "_".join(parts[1:])
    return rules_root / bucket / slug


def _write_draft(
    draft: DraftFiles, meta: RuleMeta, rules_root: Path
) -> Path:
    out_dir = _rule_dir_for(meta, rules_root)
    if out_dir.exists():
        raise NewRuleError(f"refusing to overwrite existing rule at {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=False)
    (out_dir / "rule.py").write_text(draft.rule_py.rstrip() + "\n", encoding="utf-8")
    (out_dir / "meta.yaml").write_text(draft.meta_yaml.rstrip() + "\n", encoding="utf-8")
    # Pre-create fixtures dirs so the human knows where to put examples.
    (out_dir / "fixtures" / "pos").mkdir(parents=True, exist_ok=True)
    (out_dir / "fixtures" / "neg").mkdir(parents=True, exist_ok=True)
    return out_dir


def draft_new_rule(
    *,
    intent: str,
    client: LLMClient,
    owner: str,
    rules_root: Path,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> NewRuleResult:
    """Drive the LLM → validate → retry loop and write the rule on success."""
    system = read_prompt(PROMPT_VERSION).replace("{owner}", owner)
    user = f"USER INTENT: {intent.strip()}"
    transcript: list[str] = []
    last_error: str | None = None

    for attempt in range(1, max_retries + 1):
        if last_error is None:
            prompt = user
        else:
            prompt = (
                f"{user}\n\n"
                f"YOUR PREVIOUS DRAFT WAS REJECTED:\n{last_error}\n\n"
                "Produce a new draft that fixes ALL of these issues. "
                "Output the two FILE blocks only."
            )
        resp = client.chat(system=system, user=prompt)
        transcript.append(resp.text)
        try:
            draft = parse_response(resp.text)
            meta, kind = _validate_draft(draft)
        except NewRuleError as e:
            last_error = str(e)
            continue
        out_dir = _write_draft(draft, meta, rules_root)
        return NewRuleResult(
            rule_id=meta.id,
            kind=kind,
            rule_dir=out_dir,
            attempts=attempt,
            transcript=tuple(transcript),
        )

    raise NewRuleError(
        f"exhausted {max_retries} retries; last error:\n{last_error}\n\n"
        f"Last draft preserved in transcript ({len(transcript)} rounds)."
    )
