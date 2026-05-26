from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.format.code_outside_fence",
    depends_on=["sig.assistant.code_outside_fence", "sig.user.asked_no_fence"],
)
def code_outside_fence(facts: FactBag) -> Reject | None:
    if (
        facts["sig.assistant.code_outside_fence"]
        and not facts["sig.user.asked_no_fence"]
    ):
        return Reject(
            code="pol.format.code_outside_fence",
            evidence=Evidence(
                path="messages[-1].content",
                excerpt="code-looking content not wrapped in ```",
            ),
        )
    return None
