"""Report-related data models for AI Code Judge."""

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional


@dataclass
class Risk:
    """A single risk detected by the risk rule engine."""

    id: str
    file: str
    line: int
    severity: Literal["high", "medium", "low"]
    category: str
    title: str
    snippet: str = ""
    explanation: str = ""
    rule: str = ""
    fix_suggestion: str = ""


@dataclass
class RiskSummary:
    """Aggregate summary of all detected risks."""

    total_risks: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    categories_found: List[str] = field(default_factory=list)


@dataclass
class ChangedFile:
    """Test coverage information for a single changed file."""

    file: str
    existing_test: Optional[str] = None
    test_exists: bool = False
    added_methods: List[str] = field(default_factory=list)
    tested_methods: List[str] = field(default_factory=list)
    untested_methods: List[str] = field(default_factory=list)
    missing_test_cases: List[str] = field(default_factory=list)


@dataclass
class TestCoverageSummary:
    """Aggregate summary of test coverage across all changed files."""

    total_changed_methods: int = 0
    tested_methods: int = 0
    untested_methods: int = 0
    coverage_rate: float = 0.0
    files_without_tests: int = 0


@dataclass
class Inconsistency:
    """A detected API inconsistency between code and documentation."""

    endpoint: str
    type: Literal[
        "response_mismatch",
        "missing_endpoint",
        "extra_endpoint",
        "missing_error_code",
        "param_mismatch",
    ]
    severity: Literal["high", "medium", "low"]
    code_returns: Dict = field(default_factory=dict)
    doc_returns: Dict = field(default_factory=dict)
    diff: Dict = field(default_factory=lambda: {"code_only": [], "doc_only": []})
    suggestion: str = ""


@dataclass
class ApiConsistencySummary:
    """Aggregate summary of API consistency checks."""

    endpoints_in_diff: int = 0
    consistent: int = 0
    inconsistent: int = 0
    issues: Dict = field(default_factory=dict)
