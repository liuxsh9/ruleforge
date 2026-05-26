from ruleforge.core.fact_bag import FactBag
from ruleforge.core.registry import policy
from ruleforge.core.verdict import Evidence, Reject


@policy(
    id="pol.lang.zh_user_en_assistant",
    depends_on=[
        "sig.lang.user_final_is_zh",
        "sig.lang.assistant_final_is_en",
        "sig.user.asked_english_reply",
    ],
)
def lang_mismatch(facts: FactBag) -> Reject | None:
    if (
        facts["sig.lang.user_final_is_zh"]
        and facts["sig.lang.assistant_final_is_en"]
        and not facts["sig.user.asked_english_reply"]
    ):
        return Reject(
            code="pol.lang.zh_user_en_assistant",
            evidence=Evidence(
                path="messages",
                excerpt="user lang=zh, assistant lang=en, no explicit english request",
            ),
        )
    return None
