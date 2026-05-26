import re

from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_LEAK_PATTERNS = [
    re.compile(
        r"^(?:let me|let's|I'll|I will|first,?\s+(?:let|I))\s+"
        r"(?:think|analyze|break\s+down|reason|figure)",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:okay|ok|alright|so)[,\s]+(?:let me|let's)\s+(?:think|analyze)",
        re.IGNORECASE,
    ),
    re.compile(r"^(?:我需要|让我|我先|首先我)(?:先)?(?:思考|分析|想想|理一下|捋一下)"),
    re.compile(r"^(?:思考过程|reasoning|推理过程)\s*[::]", re.IGNORECASE),
]


@signal(id="sig.assistant.has_reasoning_leak_prefix")
def has_reasoning_leak_prefix(sample: Sample) -> bool:
    text = (sample.last_assistant_content() or "").lstrip()
    if not text:
        return False
    head = text[:120]
    return any(p.match(head) for p in _LEAK_PATTERNS)
