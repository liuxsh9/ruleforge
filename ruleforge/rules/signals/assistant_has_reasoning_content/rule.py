from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.has_reasoning_content")
def has_reasoning_content(sample: Sample) -> bool:
    m = sample.last_assistant()
    if m is None:
        return False
    rc = m.reasoning_content
    if rc is None:
        return False
    return rc.strip() != ""
