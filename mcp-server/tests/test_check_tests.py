"""Tests for the check_test_coverage tool."""

import os
import pytest

from ai_code_judge.tools.check_tests import (
    check_test_coverage,
    detect_lang_from_path,
    extract_added_methods,
    find_test_file,
    find_tested_methods,
    suggest_missing_test_cases,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")
MOCK_REPO = os.path.join(FIXTURES_DIR, "mock_repo")
AUTH_SERVICE_SRC = os.path.join(
    MOCK_REPO, "src", "main", "java", "com", "example", "AuthService.java"
)
AUTH_SERVICE_TEST = os.path.join(
    MOCK_REPO, "src", "test", "java", "com", "example", "AuthServiceTest.java"
)


# ---------------------------------------------------------------------------
# TestFindTestFile
# ---------------------------------------------------------------------------

def test_find_test_file_by_convention():
    """Should find AuthServiceTest.java when given AuthService.java."""
    result = find_test_file(AUTH_SERVICE_SRC, MOCK_REPO)
    assert result is not None
    assert os.path.basename(result) == "AuthServiceTest.java"


def test_find_test_file_returns_none_for_missing():
    """Should return None when no corresponding test file exists."""
    result = find_test_file(
        os.path.join(MOCK_REPO, "src", "main", "java", "com", "example", "Missing.java"),
        MOCK_REPO,
    )
    assert result is None


# ---------------------------------------------------------------------------
# TestExtractAddedMethods
# ---------------------------------------------------------------------------

def test_extract_added_methods_java():
    """Should extract Java method names from added lines."""
    added_lines = [
        "public boolean verifyCode(String phone, String code) {",
        'if (phone == null || code == null) {',
        "return false;",
        "}",
        "public boolean resendCode(String phone) {",
        'if (phone == null) {',
        "return false;",
        "}",
        "return true;",
        "}",
    ]
    methods = extract_added_methods(added_lines, "java")
    assert "verifyCode" in methods
    assert "resendCode" in methods


def test_extract_added_methods_python():
    """Should extract Python method/function names from added lines."""
    added_lines = [
        "def login(username, password):",
        "    return check_credentials(username, password)",
        "def logout():",
        "    clear_session()",
        "async def fetch_user(user_id):",
        "    return await db.get(user_id)",
    ]
    methods = extract_added_methods(added_lines, "python")
    assert "login" in methods
    assert "logout" in methods
    assert "fetch_user" in methods


# ---------------------------------------------------------------------------
# TestCheckTestCoverage
# ---------------------------------------------------------------------------

def _make_diff_json(files: list) -> dict:
    """Build a minimal diff_json dict from a list of per-file dicts."""
    return {
        "files": files,
        "summary": {
            "total_files": len(files),
            "total_additions": 0,
            "total_deletions": 0,
            "languages": [],
        },
    }


def _make_file(path: str, language: str, hunks: list) -> dict:
    """Build a per-file dict mimicking parse_unified_diff output."""
    additions = sum(
        1 for h in hunks for l in h.get("lines", []) if l.get("type") == "added"
    )
    return {
        "path": path,
        "status": "modified",
        "language": language,
        "changes": {"additions": additions, "deletions": 0},
        "hunks": hunks,
    }


def _make_hunk(added_lines: list, new_start: int = 40) -> dict:
    """Build a single hunk dict with the given added lines."""
    lines = [{"type": "added", "content": content} for content in added_lines]
    return {
        "old_start": 1,
        "new_start": new_start,
        "header": f"@@ -1,0 +{new_start},{len(added_lines)} @@",
        "lines": lines,
    }


def test_finds_untested_method():
    """Should report resendCode as untested when only testVerifyCode exists."""
    hunks = _make_hunk([
        "public boolean verifyCode(String phone, String code) {",
        "    return code.equals(\"123456\");",
        "}",
        "",
        "public boolean resendCode(String phone) {",
        "    return true;",
        "}",
    ])
    file_entry = _make_file(AUTH_SERVICE_SRC, "java", [hunks])
    diff_json = _make_diff_json([file_entry])

    result = check_test_coverage(diff_json, repo_path=MOCK_REPO)

    # Should have one changed file entry
    assert len(result["changed_files"]) == 1
    cf = result["changed_files"][0]
    assert cf["test_exists"] is True
    assert "verifyCode" in cf["added_methods"]
    assert "resendCode" in cf["added_methods"]
    assert "verifyCode" in cf["tested_methods"]
    assert "resendCode" in cf["untested_methods"]
    assert cf["existing_test"] is not None


def test_suggests_missing_test_cases():
    """Should provide keyword-based suggestions for untested methods."""
    suggestions = suggest_missing_test_cases("verifyCode", "java")
    # verifyCode has "verify" keyword — should suggest null-check and edge cases
    assert isinstance(suggestions, list)
    assert len(suggestions) > 0


def test_handles_empty_diff():
    """Should return empty results for an empty diff."""
    diff_json = _make_diff_json([])
    result = check_test_coverage(diff_json, repo_path=MOCK_REPO)
    assert result["changed_files"] == []
    assert result["summary"]["total_changed_methods"] == 0
    assert result["summary"]["untested_methods"] == 0
    assert result["summary"]["coverage_rate"] == 0.0
