from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.format.empty_assistant",
    depends_on=["sig.assistant.content_empty"],
)
def empty_assistant(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.content_empty"]:
        return Reject(
            code="pol.format.empty_assistant",
            evidence=Evidence(path="messages[-1].content", excerpt="(empty)"),
        )
    return None
