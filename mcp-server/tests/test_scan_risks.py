"""Tests for the scan_risk_patterns tool."""

import pytest

from ai_code_judge.tools.scan_risks import scan_risk_patterns


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_diff_json(files: list[dict]) -> dict:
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


def _make_file(path: str, language: str, hunks: list[dict]) -> dict:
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


def _make_hunk(added_lines: list[str], new_start: int = 40) -> dict:
    """Build a single hunk dict with the given added lines."""
    lines = [{"type": "added", "content": content} for content in added_lines]
    return {
        "old_start": 1,
        "new_start": new_start,
        "header": f"@@ -1,0 +{new_start},{len(added_lines)} @@",
        "lines": lines,
    }


# ---------------------------------------------------------------------------
# Test 1: scan Java diff finds null_safety risks
# ---------------------------------------------------------------------------

def test_scans_java_diff_and_finds_risks():
    """A diff with redis.get() + .equals() should find a null_safety risk."""
    hunks = _make_hunk([
        'String val = redis.get("mykey");',
        'if (val.equals("expected")) {',
        '    return true;',
        '}',
    ])
    file_entry = _make_file("UserService.java", "java", [hunks])
    diff_json = _make_diff_json([file_entry])

    result = scan_risk_patterns(diff_json, language="java")

    assert len(result["risks"]) == 1
    risk = result["risks"][0]
    assert risk["id"] == "RISK-1"
    assert risk["category"] == "null-safety"
    assert risk["severity"] == "high"
    assert risk["file"] == "UserService.java"
    assert "redis" in risk["snippet"].lower() or "equals" in risk["snippet"]
    assert result["summary"]["total_risks"] == 1
    assert result["summary"]["high"] >= 1
    assert "null-safety" in result["summary"]["categories_found"]


# ---------------------------------------------------------------------------
# Test 2: scan Python diff finds risks
# ---------------------------------------------------------------------------

def test_scans_python_diff_and_finds_risks():
    """A diff with a bare except should find a security risk."""
    hunks = _make_hunk(["except:"], new_start=10)
    file_entry = _make_file("app.py", "python", [hunks])
    diff_json = _make_diff_json([file_entry])

    result = scan_risk_patterns(diff_json, language="python")

    assert len(result["risks"]) >= 1
    risks_secure = [r for r in result["risks"] if r["category"] == "security"]
    assert len(risks_secure) >= 1
    assert result["summary"]["total_risks"] >= 1


# ---------------------------------------------------------------------------
# Test 3: filter by rule set (category)
# ---------------------------------------------------------------------------

def test_filter_by_rule_set():
    """Only null-safety category rules should fire when rules=['null_safety']."""
    hunks = _make_hunk(["except:"], new_start=10)
    file_entry = _make_file("app.py", "python", [hunks])
    diff_json = _make_diff_json([file_entry])

    result = scan_risk_patterns(diff_json, language="python", rules=["null_safety"])

    # null-safety rules only apply to Java, so Python diff yields no risks
    for risk in result["risks"]:
        assert risk["category"] == "null-safety"
    # With only null-safety filtered on a Python diff, should be empty
    # (null-safety rules are Java-only)
    assert result["summary"]["total_risks"] == 0


# ---------------------------------------------------------------------------
# Test 4: empty diff returns no risks
# ---------------------------------------------------------------------------

def test_empty_diff_returns_no_risks():
    """An empty diff should produce zero risks."""
    diff_json = _make_diff_json([])

    result = scan_risk_patterns(diff_json)

    assert result["risks"] == []
    assert result["summary"]["total_risks"] == 0
    assert result["summary"]["high"] == 0
    assert result["summary"]["medium"] == 0
    assert result["summary"]["low"] == 0
    assert result["summary"]["categories_found"] == []
