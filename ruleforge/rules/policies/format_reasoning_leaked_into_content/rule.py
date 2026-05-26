from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.format.reasoning_leaked_into_content",
    depends_on=["sig.assistant.has_reasoning_leak_prefix"],
)
def reasoning_leaked(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.has_reasoning_leak_prefix"]:
        return Reject(
            code="pol.format.reasoning_leaked_into_content",
            evidence=Evidence(path="messages[-1].content[:120]"),
        )
    return None
