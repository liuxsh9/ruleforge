import pytest
from ruleforge.core.engine import Engine, RuleSet
from ruleforge.core.fact_bag import FactBag
from ruleforge.core.meta import RuleMeta
from ruleforge.core.registry import (
    signal, policy, registered_signals, registered_policies, clear_registry,
)
from ruleforge.core.sample import Sample
from ruleforge.core.verdict import Reject, Evidence
from ruleforge.core.errors import DependencyError


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def _meta(id: str, kind: str, status: str = "enforce", deps=None):
    return RuleMeta(
        id=id, kind=kind, owner="t", status=status, fpr_bound=0.0,
        description="t", depends_on=deps or [],
    )


def _sample(messages):
    return Sample.model_validate({
        "version": "2.0.0",
        "meta_info": {"language": "zh", "unique_info": {"data_id": "sha256:v1:zzz"}},
        "messages": messages,
    })


def test_engine_passes_when_no_policy_rejects():
    @signal(id="sig.x")
    def sx(s: Sample): return True

    @policy(id="pol.never", depends_on=["sig.x"])
    def pn(f: FactBag):
        return None

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.never": _meta("pol.never", "policy", deps=["sig.x"]),
    })
    eng = Engine(rs, mode="enforce_only")
    r = eng.run(_sample([{"role": "user", "content": "hi"}]))
    assert r.verdict == "pass"
    assert r.reject_codes == []


def test_engine_rejects_when_policy_returns_reject():
    @signal(id="sig.x")
    def sx(s: Sample): return True

    @policy(id="pol.r", depends_on=["sig.x"])
    def pr(f: FactBag):
        return Reject(code="r", evidence=Evidence(path="messages[0]"))

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.r": _meta("pol.r", "policy", deps=["sig.x"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "reject"
    assert r.reject_codes == ["r"]
    assert r.evidences[0].path == "messages[0]"


def test_engine_collects_all_reject_codes():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.a", depends_on=["sig.x"])
    def pa(f): return Reject(code="a")

    @policy(id="pol.b", depends_on=["sig.x"])
    def pb(f): return Reject(code="b")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.a": _meta("pol.a", "policy", deps=["sig.x"]),
        "pol.b": _meta("pol.b", "policy", deps=["sig.x"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert sorted(r.reject_codes) == ["a", "b"]


def test_engine_lazy_evaluates_signals():
    calls = {"a": 0, "b": 0}

    @signal(id="sig.a")
    def sa(s):
        calls["a"] += 1
        return True

    @signal(id="sig.b")
    def sb(s):
        calls["b"] += 1
        return True

    @policy(id="pol.uses_a", depends_on=["sig.a"])
    def pa(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.a": _meta("sig.a", "signal"),
        "sig.b": _meta("sig.b", "signal"),
        "pol.uses_a": _meta("pol.uses_a", "policy", deps=["sig.a"]),
    })
    Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert calls["a"] == 1
    assert calls["b"] == 0


def test_engine_shadow_only_excluded_in_enforce_only_mode():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.shadow_only", depends_on=["sig.x"])
    def pso(f): return Reject(code="shadow")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal", status="enforce"),
        "pol.shadow_only": _meta("pol.shadow_only", "policy",
                                 status="shadow", deps=["sig.x"]),
    })
    r = Engine(rs, mode="enforce_only").run(
        _sample([{"role": "user", "content": "x"}])
    )
    assert r.verdict == "pass"


def test_engine_shadow_inclusive_runs_shadow_policies():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.shadow_only", depends_on=["sig.x"])
    def pso(f): return Reject(code="shadow")

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.shadow_only": _meta("pol.shadow_only", "policy",
                                 status="shadow", deps=["sig.x"]),
    })
    r = Engine(rs, mode="shadow_inclusive").run(
        _sample([{"role": "user", "content": "x"}])
    )
    assert r.verdict == "reject"


def test_engine_signal_exception_isolated():
    @signal(id="sig.boom")
    def sb(s): raise RuntimeError("boom")

    @policy(id="pol.uses_boom", depends_on=["sig.boom"])
    def pb(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.boom": _meta("sig.boom", "signal"),
        "pol.uses_boom": _meta("pol.uses_boom", "policy", deps=["sig.boom"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "pass"
    assert r.errors and r.errors[0]["rule_id"] == "sig.boom"


def test_engine_missing_dependency_raises_at_construction():
    @policy(id="pol.bad", depends_on=["sig.does_not_exist"])
    def pb(f): return None

    with pytest.raises(DependencyError):
        RuleSet.from_registry(meta_index={
            "pol.bad": _meta("pol.bad", "policy", deps=["sig.does_not_exist"]),
        })


def test_engine_skips_deprecated_policies():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.dep", depends_on=["sig.x"])
    def pd(f): return Reject(code="dep")

    meta_dep = RuleMeta(id="pol.dep", kind="policy", owner="t",
                        status="deprecated", fpr_bound=0.0,
                        description="t", depends_on=["sig.x"],
                        deprecated_reason="superseded")
    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.dep": meta_dep,
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "pass"


def test_engine_policy_non_reject_return_is_error():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.bad", depends_on=["sig.x"])
    def pb(f): return "not a reject"  # type: ignore[return-value]

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.bad": _meta("pol.bad", "policy", deps=["sig.x"]),
    })
    r = Engine(rs).run(_sample([{"role": "user", "content": "x"}]))
    assert r.verdict == "pass"
    assert any(e["rule_id"] == "pol.bad" for e in r.errors)


def test_engine_last_facts_returns_most_recent():
    @signal(id="sig.x")
    def sx(s): return True

    @policy(id="pol.p", depends_on=["sig.x"])
    def pp(f): return None

    rs = RuleSet.from_registry(meta_index={
        "sig.x": _meta("sig.x", "signal"),
        "pol.p": _meta("pol.p", "policy", deps=["sig.x"]),
    })
    eng = Engine(rs)
    eng.run(_sample([{"role": "user", "content": "x"}]))
    assert eng.last_facts()["sig.x"] is True


def test_engine_signal_topo_order():
    """Signals with signal-to-signal deps must run in dependency order."""
    order: list[str] = []

    # Register B first (which depends on A), then A — reverse order.
    @signal(id="sig.b", depends_on=["sig.a"])
    def sb(s: Sample):
        order.append("sig.b")
        return True

    @signal(id="sig.a")
    def sa(s: Sample):
        order.append("sig.a")
        return True

    @policy(id="pol.uses_b", depends_on=["sig.b"])
    def pub(f: FactBag):
        return None

    rs = RuleSet.from_registry(meta_index={
        "sig.a": _meta("sig.a", "signal"),
        "sig.b": _meta("sig.b", "signal", deps=["sig.a"]),
        "pol.uses_b": _meta("pol.uses_b", "policy", deps=["sig.b"]),
    })
    eng = Engine(rs, mode="enforce_only")
    eng.run(_sample([{"role": "user", "content": "hi"}]))
    assert "sig.a" in order and "sig.b" in order
    assert order.index("sig.a") < order.index("sig.b")
    facts = eng.last_facts()
    assert facts["sig.a"] is True
    assert facts["sig.b"] is True


def test_engine_last_facts_before_run_raises():
    rs = RuleSet.from_registry(meta_index={})
    eng = Engine(rs)
    with pytest.raises(RuntimeError):
        eng.last_facts()
