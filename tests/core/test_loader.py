import textwrap
from pathlib import Path

import pytest

from ruleforge.core.errors import RuleSpecError
from ruleforge.core.loader import load_rules_from_dir
from ruleforge.core.registry import clear_registry


@pytest.fixture(autouse=True)
def _isolate():
    clear_registry()
    yield
    clear_registry()


def _make_rule(root: Path, kind: str, slug: str, rule_id: str,
               body: str, deps=None, status="shadow"):
    d = root / kind / slug
    d.mkdir(parents=True)
    (d / "__init__.py").write_text("")
    (d / "rule.py").write_text(textwrap.dedent(body))
    depends_lines = "\ndepends_on:\n" + "".join(f"  - {x}\n" for x in (deps or [])) if deps else ""
    (d / "meta.yaml").write_text(textwrap.dedent(f"""
        id: {rule_id}
        kind: {'signal' if kind == 'signals' else 'policy'}
        owner: lxs
        status: {status}
        fpr_bound: 0.0
        description: test rule
    """) + depends_lines)


def test_loads_signal_and_policy_tree(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    (pkg_root / "policies").mkdir()
    (pkg_root / "policies" / "__init__.py").write_text("")

    _make_rule(pkg_root, "signals", "s_a", "sig.t.a", """
        from ruleforge.core.registry import signal

        @signal(id="sig.t.a")
        def s(sample):
            return True
    """)

    _make_rule(pkg_root, "policies", "p_x", "pol.t.x", """
        from ruleforge.core.registry import policy

        @policy(id="pol.t.x", depends_on=["sig.t.a"])
        def p(facts):
            return None
    """, deps=["sig.t.a"])

    loaded = load_rules_from_dir(pkg_root)
    assert "sig.t.a" in loaded.signals
    assert "pol.t.x" in loaded.policies
    assert loaded.meta_index["sig.t.a"].kind == "signal"
    assert loaded.meta_index["pol.t.x"].depends_on == ["sig.t.a"]


def test_loader_errors_when_meta_id_mismatches_decorator(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")

    _make_rule(pkg_root, "signals", "s_a", "sig.wrong_id", """
        from ruleforge.core.registry import signal

        @signal(id="sig.right_id")
        def s(sample):
            return True
    """)

    with pytest.raises(RuleSpecError):
        load_rules_from_dir(pkg_root)


def test_loader_errors_on_rule_without_meta_yaml(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    d = pkg_root / "signals" / "lone"
    d.mkdir()
    (d / "__init__.py").write_text("")
    (d / "rule.py").write_text(textwrap.dedent("""
        from ruleforge.core.registry import signal

        @signal(id="sig.lone")
        def s(sample):
            return True
    """))

    with pytest.raises(RuleSpecError, match="missing meta.yaml"):
        load_rules_from_dir(pkg_root)


def test_loader_errors_on_meta_yaml_without_rule_py(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")
    d = pkg_root / "signals" / "ghost"
    d.mkdir()
    (d / "__init__.py").write_text("")
    (d / "meta.yaml").write_text(textwrap.dedent("""
        id: sig.ghost
        kind: signal
        owner: lxs
        status: shadow
        fpr_bound: 0.0
        description: orphan
    """))

    with pytest.raises(RuleSpecError, match="meta.yaml without rule.py"):
        load_rules_from_dir(pkg_root)


def test_loader_errors_on_kind_mismatch(tmp_path):
    pkg_root = tmp_path / "rules_pkg"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    (pkg_root / "signals").mkdir()
    (pkg_root / "signals" / "__init__.py").write_text("")

    d = pkg_root / "signals" / "kindbad"
    d.mkdir()
    (d / "__init__.py").write_text("")
    (d / "rule.py").write_text(textwrap.dedent("""
        from ruleforge.core.registry import signal

        @signal(id="sig.kindbad")
        def s(sample):
            return True
    """))
    # meta.yaml says policy but registry will record sig.kindbad as signal
    (d / "meta.yaml").write_text(textwrap.dedent("""
        id: sig.kindbad
        kind: policy
        owner: lxs
        status: shadow
        fpr_bound: 0.0
        description: kind mismatch
    """))

    with pytest.raises(RuleSpecError, match="policy"):
        load_rules_from_dir(pkg_root)
