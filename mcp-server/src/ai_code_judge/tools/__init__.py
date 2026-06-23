"""Tools for AI Code Judge."""

from ai_code_judge.tools.fetch_diff import (
    fetch_diff,
    fetch_diff_local,
    parse_unified_diff,
)
from ai_code_judge.tools.parse_requirements import (
    detect_ambiguities,
    parse_requirements,
)
from ai_code_judge.tools.scan_risks import scan_risk_patterns

__all__ = [
    "detect_ambiguities",
    "fetch_diff",
    "fetch_diff_local",
    "parse_requirements",
    "parse_unified_diff",
    "scan_risk_patterns",
]
