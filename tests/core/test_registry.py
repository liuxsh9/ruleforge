import pytest
from ruleforge.core.registry import (
    Registry, signal, policy, registered_signals, registered_policies,
    clear_registry,
)
from ruleforge.core.errors import RuleConflict, RuleSpecError
from ruleforge.core.fact_bag import FactBag


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def test_signal_decorator_registers_function():
    @signal(id="sig.test.a")
    def s(sample):
        return True

    sigs = registered_signals()
    assert "sig.test.a" in sigs
    assert sigs["sig.test.a"].fn is s


def test_signal_id_must_start_with_sig_dot():
    with pytest.raises(RuleSpecError):
        @signal(id="bad.id")
        def s(sample):
            return True


def test_policy_id_must_start_with_pol_dot():
    with pytest.raises(RuleSpecError):
        @policy(id="bad.id")
        def p(facts):
            return None


def test_duplicate_signal_id_raises():
    @signal(id="sig.test.dup")
    def s1(sample):
        return True

    with pytest.raises(RuleConflict):
        @signal(id="sig.test.dup")
        def s2(sample):
            return False


def test_policy_decorator_registers_with_deps():
    @policy(id="pol.test.x", depends_on=["sig.a", "sig.b"])
    def p(facts: FactBag):
        return None

    pols = registered_policies()
    assert "pol.test.x" in pols
    assert pols["pol.test.x"].depends_on == ("sig.a", "sig.b")


def test_signal_records_source_hash():
    @signal(id="sig.test.h")
    def s(sample):
        return True

    sigs = registered_signals()
    h = sigs["sig.test.h"].version
    assert isinstance(h, str) and len(h) == 64  # sha256 hex


def test_clear_registry_resets():
    @signal(id="sig.test.c")
    def s(sample):
        return True

    clear_registry()
    assert registered_signals() == {}
