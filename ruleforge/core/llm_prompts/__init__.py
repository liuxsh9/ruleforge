"""Versioned LLM prompts.

Prompts live as .md files alongside this module. Load via `read_prompt`:

    from ruleforge.core.llm_prompts import read_prompt
    system = read_prompt("new_rule_v1")
"""

from __future__ import annotations

from pathlib import Path

_DIR = Path(__file__).resolve().parent


def read_prompt(name: str) -> str:
    """Load a versioned prompt by stem (without .md)."""
    p = _DIR / f"{name}.md"
    if not p.is_file():
        raise FileNotFoundError(f"prompt not found: {p}")
    return p.read_text(encoding="utf-8")
