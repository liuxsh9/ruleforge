class RuleForgeError(Exception):
    pass


class RuleSpecError(RuleForgeError):
    """Rule definition violates spec (bad id format, missing meta, etc.)."""


class RuleConflict(RuleForgeError):
    """Two rules registered with the same id."""


class FixtureViolation(RuleForgeError):
    """Fixture expectation does not match rule output."""


class DependencyError(RuleForgeError):
    """Policy depends on a signal that is missing or deprecated."""
