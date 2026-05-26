from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.assistant.content_empty")
def content_empty(sample: Sample) -> bool:
    content = sample.last_assistant_content()
    if content is None:
        return True
    return content.strip() == ""
