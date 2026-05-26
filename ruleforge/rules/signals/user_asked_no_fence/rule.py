import re

from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample

_PATTERNS = [
    re.compile(
        r"(?i)\b(?:no|don't|without|avoid)\s+"
        r"(?:markdown|code\s*block|backticks?|fences?|formatting)"
    ),
    re.compile(r"(?i)plain\s+text\s+(?:only|please|answer|response)"),
    re.compile(r"(?:不要|别|无需)(?:用|使用)?(?:markdown|代码块|反引号|围栏)"),
    re.compile(r"纯(?:文本|文字)(?:答复|回复|输出|回答)"),
]


@signal(id="sig.user.asked_no_fence")
def asked_no_fence(sample: Sample) -> bool:
    for m in sample.user_messages():
        if not m.content:
            continue
        for p in _PATTERNS:
            if p.search(m.content):
                return True
    return False
