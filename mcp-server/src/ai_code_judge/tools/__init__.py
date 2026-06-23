"""Tools for AI Code Judge."""

from ai_code_judge.tools.check_tests import check_test_coverage
from ai_code_judge.tools.compare_apis import (
    compare_api_consistency,
    extract_endpoints_from_diff,
    extract_return_fields,
    parse_openapi_endpoints,
)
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
    "check_test_coverage",
    "compare_api_consistency",
    "detect_ambiguities",
    "extract_endpoints_from_diff",
    "extract_return_fields",
    "fetch_diff",
    "fetch_diff_local",
    "parse_openapi_endpoints",
    "parse_requirements",
    "parse_unified_diff",
    "scan_risk_patterns",
]
