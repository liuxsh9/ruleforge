from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules._lib.text import is_mostly_en


@signal(id="sig.lang.assistant_final_is_en")
def assistant_final_is_en(sample: Sample) -> bool:
    text = sample.last_assistant_content()
    return text is not None and is_mostly_en(text)
