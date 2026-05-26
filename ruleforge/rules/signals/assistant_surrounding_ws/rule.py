from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.surrounding_ws")
def has_surrounding_ws(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if content is None or content == "":
        return False
    return content != content.strip()
