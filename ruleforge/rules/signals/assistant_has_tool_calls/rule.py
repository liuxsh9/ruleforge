from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.has_tool_calls")
def has_tool_calls(sample: Sample) -> bool:
    m = sample.last_assistant()
    if m is None:
        return False
    return bool(m.tool_calls)
