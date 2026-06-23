"""Tests for language-agnostic risk rules."""

import pytest

from ai_code_judge.rules.base import BaseRule
from ai_code_judge.rules.hardcoded_secret import HardcodedSecretRule
from ai_code_judge.rules.todo_markers import TodoMarkerRule
from ai_code_judge.rules import ALL_RULES


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_hunk(added_lines: list[str]) -> list[dict]:
    """Create a minimal hunk dict with the given added lines."""
    lines = []
    for idx, content in enumerate(added_lines):
        lines.append({"type": "added", "content": content})
    return [{"old_start": 1, "new_start": 1, "header": "@@ -1,0 +1,2 @@", "lines": lines}]


def make_hunk_with_context(
    added_lines: list[str], context_lines: list[str]
) -> list[dict]:
    """Create a hunk with both added and context lines."""
    lines = []
    for content in context_lines:
        lines.append({"type": "context", "content": content})
    for idx, content in enumerate(added_lines):
        lines.append({"type": "added", "content": content})
    return [{"old_start": 1, "new_start": 1, "header": "@@ -1,3 +1,5 @@", "lines": lines}]


# ---------------------------------------------------------------------------
# BaseRule
# ---------------------------------------------------------------------------

class TestBaseRule:
    """Tests for the BaseRule abstract base class."""

    def test_applies_to_empty_languages(self):
        """A rule with empty languages list should apply to any language."""

        class AnyLanguageRule(BaseRule):
            rule_id = "TEST-001"
            category = "test"
            severity = "low"
            title = "Test Rule"
            explanation = "Test explanation"
            fix_suggestion = "Test fix"
            languages = []

            def match(self, hunks, file_path, language):
                return []

        rule = AnyLanguageRule()
        assert rule.applies_to("python") is True
        assert rule.applies_to("java") is True
        assert rule.applies_to("ruby") is True

    def test_applies_to_specific_language(self):
        """A rule with specific languages should only apply to those."""

        class JavaOnlyRule(BaseRule):
            rule_id = "TEST-002"
            category = "test"
            severity = "low"
            title = "Java Rule"
            explanation = "Java test"
            fix_suggestion = "Use better Java"
            languages = ["java", "kotlin"]

            def match(self, hunks, file_path, language):
                return []

        rule = JavaOnlyRule()
        assert rule.applies_to("java") is True
        assert rule.applies_to("kotlin") is True
        assert rule.applies_to("python") is False
        assert rule.applies_to("javascript") is False

    def test_make_risk_returns_dict_with_all_keys(self):
        """_make_risk should return a dict with all expected keys and RISK- prefix."""

        class SampleRule(BaseRule):
            rule_id = "SAMPLE"
            category = "security"
            severity = "high"
            title = "Sample Title"
            explanation = "Sample explanation"
            fix_suggestion = "Sample fix"
            languages = []

            def match(self, hunks, file_path, language):
                return []

        rule = SampleRule()
        risk = rule._make_risk("test.py", 42, "secret = 'abc123'")

        assert isinstance(risk, dict)
        assert risk["id"] == "RISK-SAMPLE"
        assert risk["file"] == "test.py"
        assert risk["line"] == 42
        assert risk["severity"] == "high"
        assert risk["category"] == "security"
        assert risk["title"] == "Sample Title"
        assert risk["snippet"] == "secret = 'abc123'"
        assert risk["explanation"] == "Sample explanation"
        assert risk["rule"] == "SAMPLE"
        assert risk["fix_suggestion"] == "Sample fix"

    def test_cannot_instantiate_base_rule_directly(self):
        """BaseRule should not be instantiable directly (abstract)."""
        with pytest.raises(TypeError):
            BaseRule()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# HardcodedSecretRule
# ---------------------------------------------------------------------------

class TestHardcodedSecretRule:
    """Tests for the HardcodedSecretRule."""

    def test_detects_password_assignment(self):
        """Should detect a hardcoded password string."""
        rule = HardcodedSecretRule()
        hunks = make_hunk(['password = "super-secret-123"'])
        results = rule.match(hunks, "config.py", "python")

        assert len(results) == 1
        assert results[0]["id"] == "RISK-HARDCODED-SECRET"
        assert results[0]["severity"] == "high"
        assert "password" in results[0]["snippet"].lower()

    def test_ignores_env_var_patterns(self):
        """Should NOT flag env var lookups like os.getenv or process.env."""
        rule = HardcodedSecretRule()

        # os.getenv pattern
        hunks1 = make_hunk(['password = os.getenv("DB_PASSWORD")'])
        assert rule.match(hunks1, "config.py", "python") == []

        # System.getenv pattern
        hunks2 = make_hunk(['String pass = System.getenv("DB_PASS");'])
        assert rule.match(hunks2, "config.java", "java") == []

        # process.env pattern
        hunks3 = make_hunk(["const pass = process.env.DB_PASSWORD"])
        assert rule.match(hunks3, "config.js", "javascript") == []

        # shell env var pattern
        hunks4 = make_hunk(['PASSWORD="${DB_PASSWORD}"'])
        assert rule.match(hunks4, "config.sh", "shell") == []

    def test_detects_api_key_assignment(self):
        """Should detect hardcoded API key assignments."""
        rule = HardcodedSecretRule()

        hunks = make_hunk(['api_key = "sk-abc123def456ghi789"'])
        results = rule.match(hunks, "config.py", "python")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-HARDCODED-SECRET"

    def test_ignores_short_or_meaningless_strings(self):
        """Should NOT flag assignments with short or empty string values."""
        rule = HardcodedSecretRule()

        # Empty string
        hunks1 = make_hunk(['password = ""'])
        assert rule.match(hunks1, "config.py", "python") == []

        # Very short value (less than typical secret length)
        hunks2 = make_hunk(['password = "abc"'])
        assert rule.match(hunks2, "config.py", "python") == []

        # Non-secret variable with similar name
        hunks3 = make_hunk(['token_type = "bearer"'])
        assert rule.match(hunks3, "config.py", "python") == []

    def test_detects_github_token(self):
        """Should detect GitHub personal access tokens."""
        rule = HardcodedSecretRule()

        hunks = make_hunk(['token = "ghp_abc123def456ghi789jkl012"'])
        results = rule.match(hunks, "config.py", "python")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-HARDCODED-SECRET"

    def test_detects_private_key_begin(self):
        """Should detect private key BEGIN markers."""
        rule = HardcodedSecretRule()

        hunks = make_hunk(
            ['private_key = "-----BEGIN RSA PRIVATE KEY-----\\nabc123\\n-----END RSA PRIVATE KEY-----"']
        )
        results = rule.match(hunks, "config.py", "python")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-HARDCODED-SECRET"


# ---------------------------------------------------------------------------
# TodoMarkerRule
# ---------------------------------------------------------------------------

class TestTodoMarkerRule:
    """Tests for the TodoMarkerRule."""

    def test_detects_todo_in_added_line(self):
        """Should detect TODO markers in added lines."""
        rule = TodoMarkerRule()

        hunks = make_hunk(["def foo():", "    # TODO: implement this"])
        results = rule.match(hunks, "module.py", "python")

        assert len(results) == 1
        todo_result = results[0]
        assert todo_result["id"] == "RISK-TODO-MARKER"
        assert todo_result["severity"] == "medium"
        assert "TODO" in todo_result["snippet"]

    def test_ignores_todo_in_context_lines(self):
        """Should NOT flag TODO markers in context (unchanged) lines."""
        rule = TodoMarkerRule()

        hunks = make_hunk_with_context(
            added_lines=["    x = x + 1"],
            context_lines=["    # TODO: fix this later"],
        )

        results = rule.match(hunks, "module.py", "python")
        # Only the added line (x = x + 1) is checked — no TODO there
        assert len(results) == 0

    def test_detects_all_variants(self):
        """Should detect TODO, FIXME, HACK, XXX, and WORKAROUND markers."""
        rule = TodoMarkerRule()

        markers = ["TODO", "FIXME", "HACK", "XXX", "WORKAROUND"]
        for marker in markers:
            hunks = make_hunk([f"// {marker}: needs cleanup"])
            results = rule.match(hunks, "test.js", "javascript")
            assert len(results) == 1, f"Expected 1 result for marker: {marker}"
            assert results[0]["id"] == "RISK-TODO-MARKER"

    def test_detects_markers_case_insensitive(self):
        """Should detect markers regardless of case."""
        rule = TodoMarkerRule()

        for marker in ["todo", "Todo", "fixme", "FixMe", "hack", "Hack", "xxx", "Xxx", "workaround"]:
            hunks = make_hunk([f"# {marker}: do something"])
            results = rule.match(hunks, "script.py", "python")
            assert len(results) == 1, f"Expected 1 result for marker: {marker}"


# ---------------------------------------------------------------------------
# ALL_RULES
# ---------------------------------------------------------------------------

class TestAllRules:
    """Tests for the ALL_RULES registry."""

    def test_all_rules_contains_both_rules(self):
        """ALL_RULES should contain HardcodedSecretRule and TodoMarkerRule."""
        rule_types = [type(r) for r in ALL_RULES]
        assert HardcodedSecretRule in rule_types
        assert TodoMarkerRule in rule_types
        assert len(ALL_RULES) == 14
