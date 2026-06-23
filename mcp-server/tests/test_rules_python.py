"""Tests for Python-specific risk detection rules."""

import pytest

from ai_code_judge.rules.python_rules import (
    BareExceptRule,
    SqlInjectionFStringRule,
    RequestWithoutTimeoutRule,
    MutableDefaultArgRule,
    OsSystemInjectionRule,
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_hunk(added_lines: list[str]) -> list[dict]:
    """Create a minimal hunk dict with the given added lines."""
    lines = []
    for content in added_lines:
        lines.append({"type": "added", "content": content})
    return [
        {
            "old_start": 1,
            "new_start": 1,
            "header": "@@ -1,0 +1,2 @@",
            "lines": lines,
        }
    ]


# ---------------------------------------------------------------------------
# BareExceptRule
# ---------------------------------------------------------------------------


class TestBareExceptRule:
    """Tests for the BareExceptRule."""

    def test_detects_bare_except(self):
        """Should detect a bare `except:` clause without exception type."""
        rule = BareExceptRule()
        hunks = make_hunk(["except:"])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-BARE-EXCEPT"
        assert results[0]["severity"] == "medium"

    def test_ignores_typed_except(self):
        """Should NOT flag `except ValueError:` with a specific type."""
        rule = BareExceptRule()
        hunks = make_hunk(["except ValueError as e:"])
        results = rule.match(hunks, "test.py", "python")

        assert results == []


# ---------------------------------------------------------------------------
# SqlInjectionFStringRule
# ---------------------------------------------------------------------------


class TestSqlInjectionFStringRule:
    """Tests for the SqlInjectionFStringRule."""

    def test_detects_fstring_sql(self):
        """Should detect SQL SELECT inside an f-string."""
        rule = SqlInjectionFStringRule()
        hunks = make_hunk(['query = f"SELECT * FROM users WHERE id = {user_id}"'])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-SQL-FSTRING-INJECTION"
        assert results[0]["severity"] == "high"

    def test_ignores_fstring_without_sql(self):
        """Should NOT flag an f-string that does not contain SQL keywords."""
        rule = SqlInjectionFStringRule()
        hunks = make_hunk(['message = f"Hello, {name}!"'])
        results = rule.match(hunks, "test.py", "python")

        assert results == []


# ---------------------------------------------------------------------------
# RequestWithoutTimeoutRule
# ---------------------------------------------------------------------------


class TestRequestWithoutTimeoutRule:
    """Tests for the RequestWithoutTimeoutRule."""

    def test_detects_request_without_timeout(self):
        """Should detect requests.get() call without a timeout parameter."""
        rule = RequestWithoutTimeoutRule()
        hunks = make_hunk(['response = requests.get("https://example.com/api")'])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-REQUEST-NO-TIMEOUT"
        assert results[0]["severity"] == "medium"

    def test_ignores_request_with_timeout(self):
        """Should NOT flag requests.get() call that includes a timeout."""
        rule = RequestWithoutTimeoutRule()
        hunks = make_hunk(
            ['response = requests.get("https://example.com/api", timeout=30)']
        )
        results = rule.match(hunks, "test.py", "python")

        assert results == []


# ---------------------------------------------------------------------------
# MutableDefaultArgRule
# ---------------------------------------------------------------------------


class TestMutableDefaultArgRule:
    """Tests for the MutableDefaultArgRule."""

    def test_detects_mutable_list_default(self):
        """Should detect a function with a mutable list ([]) as default argument."""
        rule = MutableDefaultArgRule()
        hunks = make_hunk(["def process_items(items=[]):"])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-MUTABLE-DEFAULT-ARG"
        assert results[0]["severity"] == "low"

    def test_detects_mutable_dict_default(self):
        """Should detect a function with a mutable dict ({}) as default argument."""
        rule = MutableDefaultArgRule()
        hunks = make_hunk(["def process_config(config={}):"])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-MUTABLE-DEFAULT-ARG"
        assert results[0]["severity"] == "low"

    def test_ignores_none_default(self):
        """Should NOT flag a function using None as the default argument."""
        rule = MutableDefaultArgRule()
        hunks = make_hunk(["def process_items(items=None):"])
        results = rule.match(hunks, "test.py", "python")

        assert results == []


# ---------------------------------------------------------------------------
# OsSystemInjectionRule
# ---------------------------------------------------------------------------


class TestOsSystemInjectionRule:
    """Tests for the OsSystemInjectionRule."""

    def test_detects_os_system_with_concatenation(self):
        """Should detect os.system() with string concatenation using a variable."""
        rule = OsSystemInjectionRule()
        hunks = make_hunk(['os.system("rm -rf " + user_path)'])
        results = rule.match(hunks, "test.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-OS-SYSTEM-INJECTION"
        assert results[0]["severity"] == "high"

    def test_ignores_os_system_with_literal_only(self):
        """Should NOT flag os.system() call with only a literal string (no variable)."""
        rule = OsSystemInjectionRule()
        hunks = make_hunk(['os.system("echo hello")'])
        results = rule.match(hunks, "test.py", "python")

        assert results == []
