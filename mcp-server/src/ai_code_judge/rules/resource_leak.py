"""Java resource leak risk rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class ConnectionNoFinallyRule(BaseRule):
    """Detects creation of closeable resources (Connection, Statement,
    ResultSet, HttpClient, InputStream, OutputStream, Reader, Writer,
    Socket, Channel) without using try-with-resources.
    """

    rule_id = "CONNECTION-NO-FINALLY"
    category = "resource-management"
    severity = "medium"
    title = "Resource Created Without Try-With-Resources"
    explanation = (
        "A closeable resource (Connection, Statement, ResultSet, "
        "HttpClient, InputStream, OutputStream, Reader, Writer, Socket, "
        "or Channel) is instantiated with 'new' but is not wrapped in a "
        "try-with-resources block. This can lead to resource leaks if the "
        "resource is not properly closed in a finally block."
    )
    fix_suggestion = (
        "Wrap the resource creation in a try-with-resources block: "
        "try (Connection conn = new Connection(...)) { ... }. "
        "This ensures the resource is automatically closed, even if an "
        "exception occurs."
    )
    languages: List[str] = ["java"]

    _RESOURCE_NEW = re.compile(
        r"new\s+(?:Connection|Statement|ResultSet|HttpClient|"
        r"InputStream|OutputStream|Reader|Writer|Socket|Channel)\b",
        re.IGNORECASE,
    )

    _TRY_WITH_RESOURCES = re.compile(r"try\s*\(")

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for resource creation without try-with-resources."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            has_resource_new = False
            has_try_with_resources = False
            resource_line_num = 0
            resource_snippet = ""

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if self._RESOURCE_NEW.search(content):
                    has_resource_new = True
                    if line_type == "added":
                        resource_line_num = line_num
                        resource_snippet = content.strip()

                if self._TRY_WITH_RESOURCES.search(content):
                    has_try_with_resources = True

                if line_type in ("context", "added"):
                    line_num += 1

            if has_resource_new and not has_try_with_resources:
                risks.append(
                    self._make_risk(
                        file_path,
                        resource_line_num or hunk.get("new_start", 0),
                        resource_snippet or "Resource without try-with-resources",
                    )
                )

        return risks
