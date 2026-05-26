import re
from typing import Any

from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_CODE_PATTERNS = [
    re.compile(
        r"^\s*(?:def|class|function|return|import|from|var|let|const|"
        r"public|private|static)\s",
        re.MULTILINE,
    ),
    re.compile(r"^\s*[a-zA-Z_][a-zA-Z0-9_]*\s*\([^)]*\)\s*[:{]", re.MULTILINE),
    re.compile(r"^\s*(?:if|for|while|try|switch)\b.*[:{]\s*$", re.MULTILINE),
    re.compile(r"^\s*(?://|#|/\*).+", re.MULTILINE),
    re.compile(r"^\s*[a-zA-Z_][a-zA-Z0-9_]*\s*=\s*[^=]", re.MULTILINE),
    re.compile(r"^\s*<\w+.*?>\s*$", re.MULTILINE),
]


def _detect_spans(text: str) -> list[dict[str, Any]]:
    """Return list of {start,end,lines} spans where code-like patterns hit."""
    if not text:
        return []
    spans: list[dict[str, Any]] = []
    lines = text.splitlines(keepends=True)
    offsets = []
    cursor = 0
    for ln in lines:
        offsets.append(cursor)
        cursor += len(ln)
    code_line_idx: list[int] = []
    for i, ln in enumerate(lines):
        for p in _CODE_PATTERNS:
            if p.search(ln):
                code_line_idx.append(i)
                break
    if not code_line_idx:
        return []
    code_set = set(code_line_idx)
    i = 0
    n = len(lines)
    while i < n:
        if i in code_set:
            j = i
            while j < n and j in code_set:
                j += 1
            run = j - i
            if run >= 3:
                start = offsets[i]
                end = offsets[j - 1] + len(lines[j - 1])
                spans.append({"start": start, "end": end, "lines": run})
            i = j
        else:
            i += 1
    return spans


@signal(id="sig.assistant.has_code_looking_blocks")
def has_code_looking_blocks(sample: Sample) -> list[dict[str, Any]]:
    return _detect_spans(sample.last_assistant_content() or "")
