"""Java SQL injection risk rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class RawSqlConcatRule(BaseRule):
    """Detects SQL statements built with string concatenation (+) or MyBatis
    ${} (unsafe parameter substitution).
    """

    rule_id = "RAW-SQL-CONCAT"
    category = "security"
    severity = "high"
    title = "SQL Statement Built With String Concatenation"
    explanation = (
        "A SQL statement is constructed using string concatenation (+) or "
        "MyBatis ${} substitution. This is vulnerable to SQL injection "
        "attacks. String concatenation with user input allows attackers to "
        "modify the SQL query structure."
    )
    fix_suggestion = (
        "Use parameterized queries (PreparedStatement with ? placeholders) "
        "or MyBatis #{} (safe parameter binding) instead of ${}. "
        "Never concatenate user input directly into SQL strings."
    )
    languages: List[str] = ["java"]

    _SQL_KEYWORDS = re.compile(
        r"\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER)\b",
        re.IGNORECASE,
    )

    _STRING_CONCAT = re.compile(
        r"""["'][^"']*["']\s*\+""",
        re.IGNORECASE,
    )

    _MYBATIS_UNSAFE = re.compile(
        r"\$\{[^}]*\}",
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for SQL concatenation or unsafe MyBatis substitution."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                # Check pattern (a): SQL keyword with string concatenation
                if self._SQL_KEYWORDS.search(content) and self._STRING_CONCAT.search(content):
                    if line_type == "added":
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                # Check pattern (b): MyBatis ${} with SQL keyword
                if self._SQL_KEYWORDS.search(content) and self._MYBATIS_UNSAFE.search(content):
                    if line_type == "added":
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks
