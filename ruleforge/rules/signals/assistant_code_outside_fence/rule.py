import re

from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules.signals.assistant_has_code_looking_blocks.rule import (
    _detect_spans,
)

_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)


def _fence_spans(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _FENCE_RE.finditer(text)]


def _inside_any(span: dict, fences: list[tuple[int, int]]) -> bool:
    s, e = span["start"], span["end"]
    return any(fs <= s and e <= fe for fs, fe in fences)


@signal(
    id="sig.assistant.code_outside_fence",
    depends_on=["sig.assistant.has_code_looking_blocks"],
)
def code_outside_fence(sample: Sample) -> bool:
    text = sample.last_assistant_content() or ""
    code_spans = _detect_spans(text)
    fences = _fence_spans(text)
    for span in code_spans:
        if not _inside_any(span, fences):
            return True
    return False
