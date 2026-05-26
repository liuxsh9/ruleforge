from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.structure.assistant_missing",
    depends_on=["sig.structure.last_role_is_assistant"],
)
def assistant_missing(facts: FactBag) -> Reject | None:
    if not facts["sig.structure.last_role_is_assistant"]:
        return Reject(
            code="pol.structure.assistant_missing",
            evidence=Evidence(
                path="messages[-1]",
                excerpt="last message is not assistant",
            ),
        )
    return None
