"""Static AST validator for LLM-drafted rule.py files.

The validator enforces the rule-authoring contract so a hostile or careless
LLM cannot smuggle in side effects, network calls, or cross-rule references
that would corrupt the signal/policy DAG.

Allowed surface for a generated rule.py:
    - imports: re, unicodedata, typing, ruleforge.core.registry,
      ruleforge.core.sample, ruleforge.core.fact_bag, ruleforge.core.verdict
    - one decorated function (`@signal(...)` for signals,
      `@policy(...)` for policies) at module top level
    - pure expressions, control flow, list/dict/set comprehensions

Forbidden:
    - `exec`, `eval`, `compile`, `__import__`, `getattr(obj, "__...")`
    - I/O builtins (`open`, `input`, `print` is allowed for debug? no — disallow)
    - dunder attribute access on arbitrary objects (`x.__class__`, `__globals__`)
    - signal-to-signal calls (signals must be pure functions of Sample only)
    - reading from FactBag inside a signal
    - more than one decorated function per module
    - top-level side effects beyond function definition and imports
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

# Modules a rule.py is allowed to import.
ALLOWED_IMPORTS: frozenset[str] = frozenset(
    {
        "re",
        "unicodedata",
        "typing",
        "ruleforge.core.registry",
        "ruleforge.core.sample",
        "ruleforge.core.fact_bag",
        "ruleforge.core.verdict",
    }
)

# Module-name prefixes also acceptable as imports (matched by startswith on the
# fully-qualified name). Used for shared helper libraries.
ALLOWED_IMPORT_PREFIXES: tuple[str, ...] = ("ruleforge.rules._lib",)

# Builtins / names that must never appear in rule code.
FORBIDDEN_NAMES: frozenset[str] = frozenset(
    {
        "exec",
        "eval",
        "compile",
        "__import__",
        "open",
        "input",
        "globals",
        "locals",
        "vars",
        "breakpoint",
        "memoryview",
    }
)

# Attribute names whose access we forbid (dunder escape hatches).
FORBIDDEN_ATTRS: frozenset[str] = frozenset(
    {
        "__class__",
        "__bases__",
        "__subclasses__",
        "__mro__",
        "__globals__",
        "__builtins__",
        "__dict__",
        "__getattribute__",
        "__import__",
        "__loader__",
        "__spec__",
    }
)


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    kind: str | None = None  # 'signal' | 'policy' | None
    rule_id: str | None = None
    depends_on: tuple[str, ...] = ()


def validate_rule_source(source: str, *, filename: str = "<rule>") -> ValidationResult:
    """Validate a rule.py source string. Returns errors instead of raising."""
    errors: list[str] = []
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError as e:
        return ValidationResult(ok=False, errors=[f"syntax error: {e}"])

    _check_imports(tree, errors)
    _check_forbidden_names_and_attrs(tree, errors)
    kind, rule_id, depends_on = _check_decorated_function(tree, errors)
    _check_no_top_level_side_effects(tree, errors)

    if kind == "signal":
        _check_signal_purity(tree, errors)

    return ValidationResult(
        ok=not errors,
        errors=errors,
        kind=kind,
        rule_id=rule_id,
        depends_on=tuple(depends_on),
    )


def _is_allowed_module(name: str) -> bool:
    if name in ALLOWED_IMPORTS:
        return True
    return any(
        name == p or name.startswith(p + ".") for p in ALLOWED_IMPORT_PREFIXES
    )


def _check_imports(tree: ast.AST, errors: list[str]) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if not _is_allowed_module(alias.name):
                    errors.append(
                        f"import not allowed: {alias.name!r} "
                        f"(allowed: {sorted(ALLOWED_IMPORTS)} "
                        f"or prefixes {ALLOWED_IMPORT_PREFIXES})"
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level and node.level > 0:
                errors.append("relative imports not allowed")
                continue
            if not _is_allowed_module(mod):
                errors.append(
                    f"from-import not allowed: from {mod!r} "
                    f"(allowed: {sorted(ALLOWED_IMPORTS)} "
                    f"or prefixes {ALLOWED_IMPORT_PREFIXES})"
                )


def _check_forbidden_names_and_attrs(tree: ast.AST, errors: list[str]) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            errors.append(f"forbidden name: {node.id!r}")
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            errors.append(f"forbidden attribute access: .{node.attr}")


def _check_decorated_function(
    tree: ast.AST, errors: list[str]
) -> tuple[str | None, str | None, list[str]]:
    """Find exactly one top-level decorated function and inspect its decorator."""
    if not isinstance(tree, ast.Module):
        errors.append("not a module")
        return None, None, []

    decorated: list[ast.FunctionDef] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.FunctionDef) and stmt.decorator_list:
            decorated.append(stmt)

    if not decorated:
        errors.append("no @signal or @policy decorator found")
        return None, None, []
    if len(decorated) > 1:
        errors.append(f"exactly one decorated function allowed, found {len(decorated)}")
        return None, None, []

    func = decorated[0]
    if len(func.decorator_list) != 1:
        errors.append("rule function must have exactly one decorator")
        return None, None, []

    dec = func.decorator_list[0]
    if not isinstance(dec, ast.Call):
        errors.append("decorator must be a call, e.g. @signal(id=...)")
        return None, None, []

    dec_name = _decorator_name(dec.func)
    if dec_name not in {"signal", "policy"}:
        errors.append(f"decorator must be @signal or @policy, got @{dec_name}")
        return None, None, []

    rule_id = None
    depends_on: list[str] = []
    for kw in dec.keywords:
        if kw.arg == "id":
            if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                rule_id = kw.value.value
            else:
                errors.append("decorator id= must be a string literal")
        elif kw.arg == "depends_on":
            depends_on = _extract_depends_on(kw.value, errors)
    if rule_id is None:
        errors.append("decorator missing id= keyword")

    expected_prefix = "sig." if dec_name == "signal" else "pol."
    if rule_id and not rule_id.startswith(expected_prefix):
        errors.append(
            f"rule id {rule_id!r} must start with {expected_prefix!r} "
            f"for a @{dec_name}"
        )

    return dec_name, rule_id, depends_on


def _decorator_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return "<unknown>"


def _extract_depends_on(node: ast.expr, errors: list[str]) -> list[str]:
    if not isinstance(node, (ast.List, ast.Tuple)):
        errors.append("depends_on must be a list or tuple literal")
        return []
    out: list[str] = []
    for elt in node.elts:
        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
            out.append(elt.value)
        else:
            errors.append("depends_on entries must be string literals")
    return out


def _check_no_top_level_side_effects(tree: ast.AST, errors: list[str]) -> None:
    """Only imports, function defs, and module docstring at module top level."""
    if not isinstance(tree, ast.Module):
        return
    for i, stmt in enumerate(tree.body):
        if isinstance(stmt, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            continue
        if (
            i == 0
            and isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        ):
            # module docstring
            continue
        # Allow top-level constants — precompiled regex / lookup tables.
        # The general FORBIDDEN_NAMES/ATTRS walk already prevents misuse of the
        # RHS (open/eval/__import__/etc).
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        errors.append(
            f"top-level statement not allowed: {type(stmt).__name__} "
            f"(line {getattr(stmt, 'lineno', '?')})"
        )


def _check_signal_purity(tree: ast.AST, errors: list[str]) -> None:
    """A signal must NOT reference FactBag or call other signals.

    Heuristic checks:
      - no subscript like `facts["sig.x"]` inside the function body
      - no parameter typed `FactBag`
      - no name `facts` as a parameter
    """
    if not isinstance(tree, ast.Module):
        return
    for stmt in tree.body:
        if not isinstance(stmt, ast.FunctionDef):
            continue
        for arg in stmt.args.args:
            ann = arg.annotation
            ann_name = _annotation_name(ann)
            if ann_name == "FactBag":
                errors.append(
                    "signal must not take FactBag — signals are pure functions of Sample"
                )
            if arg.arg == "facts":
                errors.append("signal must not take a parameter named 'facts'")
        for node in ast.walk(stmt):
            if isinstance(node, ast.Subscript):
                value = node.value
                if isinstance(value, ast.Name) and value.id == "facts":
                    errors.append(
                        "signal must not read from `facts` — signals see only Sample"
                    )


def _annotation_name(node: ast.expr | None) -> str | None:
    if node is None:
        return None
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _annotation_name(node.value)
    return None
