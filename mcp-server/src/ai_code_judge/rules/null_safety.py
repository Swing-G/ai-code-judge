"""Java null-safety risk rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class NullRedisReturnRule(BaseRule):
    """Detects redis.get() or redisTemplate.opsForValue().get() followed by
    .equals()/.compareTo()/.startsWith()/.contains() without a null check.
    """

    rule_id = "NULL-REDIS-RETURN"
    category = "null-safety"
    severity = "high"
    title = "Redis Return Value Used Without Null Check"
    explanation = (
        "A value retrieved from Redis via get() is used with .equals(), "
        ".compareTo(), .startsWith(), or .contains() without first checking "
        "for null. Redis get() can return null when the key does not exist, "
        "which would cause a NullPointerException."
    )
    fix_suggestion = (
        "Add a null check before using the Redis return value. For example: "
        "if (val != null && val.equals(expected)) or use "
        "Objects.equals(val, expected) which is null-safe."
    )
    languages: List[str] = ["java"]

    _REDIS_GET_PATTERN = re.compile(
        r"(?:redis|redisTemplate)\s*(?:\.\s*opsForValue\s*\(\s*\))?\s*\.\s*get\s*\(",
        re.IGNORECASE,
    )

    _DANGEROUS_METHOD = re.compile(
        r"\.\s*(equals|compareTo|startsWith|contains)\s*\(",
        re.IGNORECASE,
    )

    _NULL_GUARD = re.compile(
        r"(==\s*null|!=\s*null|Optional\.ofNullable|Objects\.requireNonNull)",
        re.IGNORECASE,
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for redis get + dangerous method without null guard."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            has_redis_get = False
            has_dangerous_method = False
            has_null_guard = False
            danger_line_num = 0
            danger_snippet = ""

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if self._REDIS_GET_PATTERN.search(content):
                    has_redis_get = True

                if self._DANGEROUS_METHOD.search(content):
                    has_dangerous_method = True
                    if line_type == "added":
                        danger_line_num = line_num
                        danger_snippet = content.strip()

                if self._NULL_GUARD.search(content):
                    has_null_guard = True

                if line_type in ("context", "added"):
                    line_num += 1

            if has_redis_get and has_dangerous_method and not has_null_guard:
                risks.append(
                    self._make_risk(
                        file_path,
                        danger_line_num or hunk.get("new_start", 0),
                        danger_snippet or "redis get without null check",
                    )
                )

        return risks


class NullOptionalGetRule(BaseRule):
    """Detects .get() called on an Optional without isPresent() or orElse()
    being used in the same hunk.
    """

    rule_id = "NULL-OPTIONAL-GET"
    category = "null-safety"
    severity = "medium"
    title = "Optional.get() Called Without Presence Check"
    explanation = (
        "Optional.get() is called without first calling isPresent() or using "
        "orElse()/orElseGet()/orElseThrow(). This can throw "
        "NoSuchElementException if the Optional is empty."
    )
    fix_suggestion = (
        "Use .orElse(defaultValue), .orElseGet(() -> default), "
        ".orElseThrow(() -> exception), or check .isPresent() before calling .get()."
    )
    languages: List[str] = ["java"]

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for Optional.get() without isPresent/orElse."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            has_optional = False
            has_get = False
            has_safe = False
            get_line_num = 0
            get_snippet = ""

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if "Optional" in content:
                    has_optional = True

                if ".get()" in content:
                    has_get = True
                    if line_type == "added":
                        get_line_num = line_num
                        get_snippet = content.strip()

                if "isPresent" in content or "orElse" in content:
                    has_safe = True

                if line_type in ("context", "added"):
                    line_num += 1

            if has_optional and has_get and not has_safe:
                risks.append(
                    self._make_risk(
                        file_path,
                        get_line_num or hunk.get("new_start", 0),
                        get_snippet or "Optional.get() without check",
                    )
                )

        return risks


class MissingRequestValidationRule(BaseRule):
    """Detects Controller methods with public + ResponseEntity/Result but
    without @Valid annotation. Only applies to files with 'Controller' in
    the file path.
    """

    rule_id = "MISSING-REQUEST-VALIDATION"
    category = "null-safety"
    severity = "medium"
    title = "Controller Method Missing @Valid Annotation"
    explanation = (
        "A public controller method returns ResponseEntity or Result but does "
        "not use @Valid to validate the request body. This can lead to "
        "unvalidated input being processed, potentially causing null pointer "
        "exceptions or data integrity issues."
    )
    fix_suggestion = (
        "Add @Valid or @Validated annotation to the request body parameter. "
        "Example: public ResponseEntity<User> create(@Valid @RequestBody User user)"
    )
    languages: List[str] = ["java"]

    _PUBLIC_METHOD = re.compile(r"\bpublic\b")
    _RESPONSE_TYPE = re.compile(r"\b(ResponseEntity|Result)\b")
    _VALID_ANNOTATION = re.compile(r"@(?:Valid|Validated)\b")

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for unvalidated Controller methods."""
        if "Controller" not in file_path:
            return []

        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            has_public = False
            has_response_type = False
            has_valid = False
            method_line_num = 0
            method_snippet = ""

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if self._PUBLIC_METHOD.search(content):
                    has_public = True
                    if line_type == "added":
                        method_line_num = line_num
                        method_snippet = content.strip()

                if self._RESPONSE_TYPE.search(content):
                    has_response_type = True

                if self._VALID_ANNOTATION.search(content):
                    has_valid = True

                if line_type in ("context", "added"):
                    line_num += 1

            if has_public and has_response_type and not has_valid:
                risks.append(
                    self._make_risk(
                        file_path,
                        method_line_num or hunk.get("new_start", 0),
                        method_snippet or "Controller method without @Valid",
                    )
                )

        return risks
