from __future__ import annotations

import textwrap

import pytest

from ruleforge.core.ast_sandbox import validate_rule_source


def _src(s: str) -> str:
    return textwrap.dedent(s).lstrip("\n")


# --- positive cases ---------------------------------------------------------


def test_valid_signal():
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.demo.foo")
        def foo(sample: Sample) -> bool:
            return bool(sample.user_messages())
        """
    )
    r = validate_rule_source(src)
    assert r.ok, r.errors
    assert r.kind == "signal"
    assert r.rule_id == "sig.demo.foo"
    assert r.depends_on == ()


def test_valid_policy_with_depends_on():
    src = _src(
        """
        from ruleforge.core.fact_bag import FactBag
        from ruleforge.core.registry import policy
        from ruleforge.core.verdict import Evidence, Reject

        @policy(id="pol.demo.bar", depends_on=["sig.demo.foo"])
        def bar(facts: FactBag):
            if facts["sig.demo.foo"]:
                return Reject(code="pol.demo.bar", evidence=Evidence(path="x", excerpt="y"))
            return None
        """
    )
    r = validate_rule_source(src)
    assert r.ok, r.errors
    assert r.kind == "policy"
    assert r.rule_id == "pol.demo.bar"
    assert r.depends_on == ("sig.demo.foo",)


def test_module_docstring_allowed():
    src = _src(
        '''
        """rule docstring"""
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return True
        '''
    )
    r = validate_rule_source(src)
    assert r.ok, r.errors


# --- forbidden imports ------------------------------------------------------


@pytest.mark.parametrize(
    "bad_import",
    [
        "import os",
        "import sys",
        "import socket",
        "import subprocess",
        "from pathlib import Path",
        "from os import path",
        "import requests",
    ],
)
def test_forbidden_import_rejected(bad_import: str):
    src = _src(
        f"""
        {bad_import}
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("not allowed" in e for e in r.errors)


# --- forbidden names / escape hatches --------------------------------------


@pytest.mark.parametrize(
    "expr",
    [
        "exec('print(1)')",
        "eval('1+1')",
        "__import__('os')",
        "open('/etc/passwd')",
        "compile('1', '<x>', 'eval')",
    ],
)
def test_forbidden_builtins(expr: str):
    src = _src(
        f"""
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            {expr}
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("forbidden" in e for e in r.errors)


def test_forbidden_dunder_attribute():
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return bool(sample.__class__)
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("forbidden attribute" in e for e in r.errors)


# --- structural rules -------------------------------------------------------


def test_two_decorated_functions_rejected():
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.a")
        def a(sample: Sample) -> bool:
            return True

        @signal(id="sig.b")
        def b(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("exactly one" in e for e in r.errors)


def test_missing_decorator_rejected():
    src = _src(
        """
        from ruleforge.core.sample import Sample

        def y(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("no @signal or @policy" in e for e in r.errors)


def test_wrong_id_prefix_for_signal():
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="pol.wrong.prefix")
        def y(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("must start with 'sig.'" in e for e in r.errors)


def test_top_level_constant_allowed():
    """Top-level Assign is allowed — used for precompiled regex / lookup tables."""
    src = _src(
        """
        import re
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        _PAT = re.compile(r"^x")

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return bool(_PAT.match("xy"))
        """
    )
    r = validate_rule_source(src)
    assert r.ok, r.errors


def test_top_level_bare_call_rejected():
    """Bare top-level function call (real side effect) is rejected."""
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        len("hello")  # bare call has no purpose, looks like a side effect

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("top-level" in e for e in r.errors)


def test_lib_helper_import_allowed():
    src = _src(
        """
        from ruleforge.rules._lib.text import is_mostly_zh
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return is_mostly_zh("你好世界你好世界你好")
        """
    )
    r = validate_rule_source(src)
    assert r.ok, r.errors


def test_signal_to_signal_import_rejected():
    """Cannot import from another rules.signals.* module — breaks atomicity."""
    src = _src(
        """
        from ruleforge.rules.signals.something import other
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        @signal(id="sig.x.y")
        def y(sample: Sample) -> bool:
            return other(sample)
        """
    )
    r = validate_rule_source(src)
    assert not r.ok


# --- signal purity ----------------------------------------------------------


def test_signal_taking_factbag_rejected():
    src = _src(
        """
        from ruleforge.core.fact_bag import FactBag
        from ruleforge.core.registry import signal

        @signal(id="sig.x.y")
        def y(facts: FactBag) -> bool:
            return facts["sig.other"]
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
    assert any("FactBag" in e or "facts" in e for e in r.errors)


def test_signal_reading_facts_rejected():
    # Signal parameter named `facts` is the giveaway.
    src = _src(
        """
        from ruleforge.core.registry import signal

        @signal(id="sig.x.y")
        def y(facts) -> bool:
            return facts["sig.other"]
        """
    )
    r = validate_rule_source(src)
    assert not r.ok


# --- depends_on parsing -----------------------------------------------------


def test_depends_on_must_be_literal():
    src = _src(
        """
        from ruleforge.core.fact_bag import FactBag
        from ruleforge.core.registry import policy

        DEPS = ["sig.x"]

        @policy(id="pol.x", depends_on=DEPS)
        def y(facts: FactBag):
            return None
        """
    )
    r = validate_rule_source(src)
    assert not r.ok


def test_decorator_id_must_be_string_literal():
    src = _src(
        """
        from ruleforge.core.registry import signal
        from ruleforge.core.sample import Sample

        RID = "sig.x.y"

        @signal(id=RID)
        def y(sample: Sample) -> bool:
            return True
        """
    )
    r = validate_rule_source(src)
    assert not r.ok
