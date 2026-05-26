import pytest
from ruleforge.core.verdict import Evidence, Reject, SampleResult


def test_evidence_defaults_empty():
    e = Evidence()
    assert e.path is None and e.excerpt is None and e.extras == {}


def test_evidence_excerpt_is_truncated_to_200():
    e = Evidence(excerpt="x" * 500)
    assert len(e.excerpt) == 200


def test_reject_requires_code():
    with pytest.raises(Exception):
        Reject()
    r = Reject(code="lang.zh_user_en_assistant")
    assert r.code == "lang.zh_user_en_assistant"


def test_sample_result_passes():
    r = SampleResult(sample_id="x", verdict="pass", facts_hash="abc")
    assert r.verdict == "pass"
    assert r.reject_codes == []


def test_sample_result_default_errors_empty():
    r = SampleResult(sample_id="x", verdict="pass", facts_hash="abc")
    assert r.errors == []


def test_sample_result_rejects_with_codes():
    r = SampleResult(
        sample_id="x", verdict="reject", facts_hash="abc",
        reject_codes=["pol.a", "pol.b"],
        evidences=[Evidence(path="messages[1].content", excerpt="..."),
                   Evidence(path="messages[2].content")],
    )
    assert r.verdict == "reject"
    assert r.reject_codes == ["pol.a", "pol.b"]
    assert len(r.evidences) == 2
