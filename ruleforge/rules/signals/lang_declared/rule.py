from ruleforge.core.registry import signal
from ruleforge.core.sample import Sample


@signal(id="sig.lang.declared")
def declared_language(sample: Sample) -> str | None:
    return sample.declared_language()
