from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.format.surrounding_ws",
    depends_on=["sig.assistant.surrounding_ws"],
)
def surrounding_ws(facts: FactBag) -> Reject | None:
    if facts["sig.assistant.surrounding_ws"]:
        return Reject(
            code="pol.format.surrounding_ws",
            evidence=Evidence(
                path="messages[-1].content",
                excerpt="assistant content has leading/trailing whitespace",
            ),
        )
    return None
