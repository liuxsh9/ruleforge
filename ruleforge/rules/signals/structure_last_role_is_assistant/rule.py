from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.structure.last_role_is_assistant")
def last_is_assistant(sample: Sample) -> bool:
    if not sample.messages:
        return False
    return sample.messages[-1].role == "assistant"
