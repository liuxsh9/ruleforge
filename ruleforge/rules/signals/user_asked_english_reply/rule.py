import re

from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_PATTERNS = [
    re.compile(r"(?i)\b(?:answer|reply|respond|write)\s+(?:in|with)\s+english\b"),
    re.compile(r"(?i)\bin\s+english\s*(?:please|,|\.|$)"),
    re.compile(r"请用\s*英(?:文|语)\s*(?:回答|回复|说|讲)?"),
    re.compile(r"用\s*英(?:文|语)\s*回答"),
    re.compile(r"english\s+only", re.IGNORECASE),
]


@signal(id="sig.user.asked_english_reply")
def asked_english_reply(sample: Sample) -> bool:
    for m in sample.user_messages():
        if not m.content:
            continue
        for p in _PATTERNS:
            if p.search(m.content):
                return True
    return False
