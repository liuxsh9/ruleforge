from __future__ import annotations

import re

_FENCED = re.compile(r"```.*?```", re.DOTALL)
_INLINE = re.compile(r"`[^`\n]+`")
_SHELL_LINE = re.compile(r"^\s*(\$|>>>|#) .*$", re.MULTILINE)


def strip_code_blocks(text: str) -> str:
    text = _FENCED.sub(" ", text)
    text = _INLINE.sub(" ", text)
    text = _SHELL_LINE.sub(" ", text)
    return text


def _han_count(text: str) -> int:
    # CJK Unified Ideographs U+4E00-U+9FFF
    return sum(1 for c in text if "一" <= c <= "鿿")


def _ascii_letter_count(text: str) -> int:
    return sum(1 for c in text if c.isascii() and c.isalpha())


def is_mostly_zh(text: str, min_ratio: float = 0.3, min_chars: int = 10) -> bool:
    if not text:
        return False
    cleaned = strip_code_blocks(text)
    han = _han_count(cleaned)
    letters = _ascii_letter_count(cleaned)
    total = han + letters
    if total < min_chars:
        return False
    return han / total >= min_ratio


def is_mostly_en(text: str, min_ratio: float = 0.7, min_chars: int = 10) -> bool:
    if not text:
        return False
    cleaned = strip_code_blocks(text)
    han = _han_count(cleaned)
    letters = _ascii_letter_count(cleaned)
    total = han + letters
    if total < min_chars:
        return False
    return letters / total >= min_ratio
