from __future__ import annotations

from pathlib import Path

import pytest

from ruleforge.core.contract import discover_fixtures
from ruleforge.core.loader import load_rules_from_dir


RULES_ROOT = Path(__file__).resolve().parents[2] / "ruleforge" / "rules"


@pytest.fixture(scope="session")
def loaded_rules():
    return load_rules_from_dir(RULES_ROOT)


def pytest_generate_tests(metafunc):
    if "fixture_case" in metafunc.fixturenames:
        cases = discover_fixtures(RULES_ROOT) if RULES_ROOT.is_dir() else []
        ids = [f"{c.rule_id}::{c.label}/{c.path.stem}" for c in cases]
        metafunc.parametrize("fixture_case", cases, ids=ids)
