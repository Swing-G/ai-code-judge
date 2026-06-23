"""Tests for Java-specific risk rules."""

import pytest

from ai_code_judge.rules.null_safety import (
    NullRedisReturnRule,
    NullOptionalGetRule,
    MissingRequestValidationRule,
)
from ai_code_judge.rules.sql import RawSqlConcatRule
from ai_code_judge.rules.auth import PublicSensitiveEndpointRule
from ai_code_judge.rules.concurrency import SynchronizedOnRequestRule
from ai_code_judge.rules.resource_leak import ConnectionNoFinallyRule


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_hunk(added_lines: list[str]) -> list[dict]:
    """Create a minimal hunk dict with the given added lines at new_start=40."""
    lines = []
    for content in added_lines:
        lines.append({"type": "added", "content": content})
    return [{"old_start": 1, "new_start": 40, "header": "@@ -1,0 +40,0 @@", "lines": lines}]


# ---------------------------------------------------------------------------
# NullRedisReturnRule
# ---------------------------------------------------------------------------

class TestNullRedisReturnRule:
    """Tests for NullRedisReturnRule — redis.get() + .equals() without null check."""

    def test_detects_redis_get_with_equals_no_null_check(self):
        """Should detect redis.get() followed by .equals() without null guard."""
        rule = NullRedisReturnRule()
        hunks = make_hunk([
            'String val = redis.get("mykey");',
            'if (val.equals("expected")) {',
            '    return true;',
            '}',
        ])
        results = rule.match(hunks, "UserService.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-NULL-REDIS-RETURN"
        assert results[0]["severity"] == "high"

    def test_ignores_redis_get_with_null_check(self):
        """Should NOT flag redis.get() when null check precedes .equals()."""
        rule = NullRedisReturnRule()
        hunks = make_hunk([
            'String val = redis.get("mykey");',
            'if (val != null && val.equals("expected")) {',
            '    return true;',
            '}',
        ])
        results = rule.match(hunks, "UserService.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# NullOptionalGetRule
# ---------------------------------------------------------------------------

class TestNullOptionalGetRule:
    """Tests for NullOptionalGetRule — Optional.get() without isPresent/orElse."""

    def test_detects_optional_get_without_check(self):
        """Should detect Optional.get() without isPresent() or orElse()."""
        rule = NullOptionalGetRule()
        hunks = make_hunk([
            'Optional<String> opt = Optional.ofNullable(name);',
            'String value = opt.get();',
        ])
        results = rule.match(hunks, "UserService.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-NULL-OPTIONAL-GET"
        assert results[0]["severity"] == "medium"

    def test_ignores_optional_get_with_ispresent(self):
        """Should NOT flag Optional.get() when isPresent() is used."""
        rule = NullOptionalGetRule()
        hunks = make_hunk([
            'Optional<String> opt = Optional.ofNullable(name);',
            'if (opt.isPresent()) {',
            '    String value = opt.get();',
            '}',
        ])
        results = rule.match(hunks, "UserService.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# MissingRequestValidationRule
# ---------------------------------------------------------------------------

class TestMissingRequestValidationRule:
    """Tests for MissingRequestValidationRule — Controller method without @Valid."""

    def test_detects_controller_without_valid(self):
        """Should detect public controller method without @Valid annotation."""
        rule = MissingRequestValidationRule()
        hunks = make_hunk([
            '@PostMapping("/create")',
            'public ResponseEntity<User> createUser(@RequestBody User user) {',
            '    return ResponseEntity.ok(userService.save(user));',
            '}',
        ])
        results = rule.match(hunks, "UserController.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-MISSING-REQUEST-VALIDATION"
        assert results[0]["severity"] == "medium"

    def test_ignores_controller_with_valid(self):
        """Should NOT flag controller method that has @Valid annotation."""
        rule = MissingRequestValidationRule()
        hunks = make_hunk([
            '@PostMapping("/create")',
            'public ResponseEntity<User> createUser(@Valid @RequestBody User user) {',
            '    return ResponseEntity.ok(userService.save(user));',
            '}',
        ])
        results = rule.match(hunks, "UserController.java", "java")
        assert len(results) == 0

    def test_allows_validated_annotation(self):
        """Should NOT flag controller method that has @Validated annotation."""
        rule = MissingRequestValidationRule()
        hunks = make_hunk([
            '@PostMapping("/create")',
            'public ResponseEntity<User> createUser(@Validated @RequestBody User user) {',
            '    return ResponseEntity.ok(userService.save(user));',
            '}',
        ])
        results = rule.match(hunks, "UserController.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# RawSqlConcatRule
# ---------------------------------------------------------------------------

class TestRawSqlConcatRule:
    """Tests for RawSqlConcatRule — SQL with string concatenation or MyBatis ${}."""

    def test_detects_sql_with_string_concat(self):
        """Should detect SQL keyword with string concatenation (+)."""
        rule = RawSqlConcatRule()
        hunks = make_hunk([
            'String sql = "SELECT * FROM users WHERE id = " + userId;',
        ])
        results = rule.match(hunks, "UserDao.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-RAW-SQL-CONCAT"
        assert results[0]["severity"] == "high"

    def test_detects_mybatis_dollar(self):
        """Should detect MyBatis ${} unsafe parameter substitution with SQL."""
        rule = RawSqlConcatRule()
        hunks = make_hunk([
            '@Select("SELECT * FROM users WHERE id = ${userId}")',
            'User findById(@Param("userId") String userId);',
        ])
        results = rule.match(hunks, "UserDao.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-RAW-SQL-CONCAT"
        assert results[0]["severity"] == "high"

    def test_allows_mybatis_hash(self):
        """Should NOT flag MyBatis #{} safe parameter binding."""
        rule = RawSqlConcatRule()
        hunks = make_hunk([
            '@Select("SELECT * FROM users WHERE id = #{userId}")',
            'User findById(@Param("userId") String userId);',
        ])
        results = rule.match(hunks, "UserDao.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# PublicSensitiveEndpointRule
# ---------------------------------------------------------------------------

class TestPublicSensitiveEndpointRule:
    """Tests for PublicSensitiveEndpointRule — sensitive paths without auth annotations."""

    def test_detects_admin_endpoint_without_auth(self):
        """Should detect /admin path mapping without auth annotations."""
        rule = PublicSensitiveEndpointRule()
        hunks = make_hunk([
            '@DeleteMapping("/admin/users/{id}")',
            'public Result deleteUser(@PathVariable Long id) {',
            '    userService.delete(id);',
            '    return Result.success();',
            '}',
        ])
        results = rule.match(hunks, "AdminController.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-PUBLIC-SENSITIVE-ENDPOINT"
        assert results[0]["severity"] == "medium"

    def test_ignores_endpoint_with_preauthorize(self):
        """Should NOT flag endpoint with @PreAuthorize annotation."""
        rule = PublicSensitiveEndpointRule()
        hunks = make_hunk([
            '@DeleteMapping("/admin/users/{id}")',
            '@PreAuthorize("hasRole(\'ADMIN\')")',
            'public Result deleteUser(@PathVariable Long id) {',
            '    userService.delete(id);',
            '    return Result.success();',
            '}',
        ])
        results = rule.match(hunks, "AdminController.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# SynchronizedOnRequestRule
# ---------------------------------------------------------------------------

class TestSynchronizedOnRequestRule:
    """Tests for SynchronizedOnRequestRule — synchronized in non-test files."""

    def test_detects_synchronized_in_service(self):
        """Should detect synchronized keyword in non-test, non-config, non-util files."""
        rule = SynchronizedOnRequestRule()
        hunks = make_hunk([
            'public synchronized void processRequest() {',
            '    this.counter++;',
            '}',
        ])
        results = rule.match(hunks, "RequestHandler.java", "java")
        assert len(results) == 1
        assert results[0]["id"] == "RISK-SYNCHRONIZED-ON-REQUEST"
        assert results[0]["severity"] == "medium"

    def test_ignores_synchronized_in_test_file(self):
        """Should NOT flag synchronized in test/config/util files."""
        rule = SynchronizedOnRequestRule()
        hunks = make_hunk([
            'public synchronized void setUp() {',
            '    this.mockData = new ArrayList<>();',
            '}',
        ])
        results = rule.match(hunks, "RequestHandlerTest.java", "java")
        assert len(results) == 0


# ---------------------------------------------------------------------------
# ConnectionNoFinallyRule
# ---------------------------------------------------------------------------

class TestConnectionNoFinallyRule:
    """Tests for ConnectionNoFinallyRule — resource creation without try-with-resources."""

    def test_detects_connection_without_try_with_resources(self):
        """Should detect new Connection without try-with-resources."""
        rule = ConnectionNoFinallyRule()
        hunks = make_hunk([
            'Connection conn = new Connection("jdbc:mysql://localhost/db");',
            'Statement stmt = conn.createStatement();',
        ])
        results = rule.match(hunks, "DatabaseHelper.java", "java")
        assert len(results) >= 1
        assert results[0]["id"] == "RISK-CONNECTION-NO-FINALLY"
        assert results[0]["severity"] == "medium"

    def test_ignores_connection_in_try_with_resources(self):
        """Should NOT flag Connection when used in try-with-resources."""
        rule = ConnectionNoFinallyRule()
        hunks = make_hunk([
            'try (Connection conn = new Connection("jdbc:mysql://localhost/db")) {',
            '    Statement stmt = conn.createStatement();',
            '}',
        ])
        results = rule.match(hunks, "DatabaseHelper.java", "java")
        assert len(results) == 0
