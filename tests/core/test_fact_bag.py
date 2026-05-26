import pytest
from ruleforge.core.fact_bag import FactBag


def test_fact_bag_is_readable():
    fb = FactBag({"sig.a": True, "sig.b": 42},
                 {"sig.a": "v1", "sig.b": "v1"})
    assert fb["sig.a"] is True
    assert fb["sig.b"] == 42


def test_fact_bag_is_frozen():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    with pytest.raises(TypeError):
        fb["sig.a"] = False  # type: ignore[index]


def test_fact_bag_missing_key_raises():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    with pytest.raises(KeyError):
        _ = fb["sig.missing"]


def test_fact_bag_get_default():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    assert fb.get("sig.missing") is None
    assert fb.get("sig.missing", 99) == 99


def test_fact_bag_has():
    fb = FactBag({"sig.a": True}, {"sig.a": "v1"})
    assert fb.has("sig.a") is True
    assert fb.has("sig.x") is False


def test_fact_bag_hash_is_deterministic():
    fb1 = FactBag({"sig.a": True, "sig.b": 2}, {"sig.a": "v1", "sig.b": "v1"})
    fb2 = FactBag({"sig.b": 2, "sig.a": True}, {"sig.b": "v1", "sig.a": "v1"})
    assert fb1.content_hash() == fb2.content_hash()


def test_fact_bag_hash_sensitive_to_signal_version():
    fb1 = FactBag({"sig.a": True}, {"sig.a": "v1"})
    fb2 = FactBag({"sig.a": True}, {"sig.a": "v2"})
    assert fb1.content_hash() != fb2.content_hash()
