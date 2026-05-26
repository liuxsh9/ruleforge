from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample
from ruleforge.rules._lib.text import is_mostly_zh


@signal(id="sig.lang.user_final_is_zh")
def user_final_is_zh(sample: Sample) -> bool:
    text = sample.last_user_content()
    return text is not None and is_mostly_zh(text)
