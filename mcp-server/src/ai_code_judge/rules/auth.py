"""Java authentication/authorization risk rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class PublicSensitiveEndpointRule(BaseRule):
    """Detects endpoints with sensitive paths (/delete, /admin, /manage,
    /config) that are annotated with *Mapping but lack authorization
    annotations (@PreAuthorize, @Secured, @RolesAllowed).
    """

    rule_id = "PUBLIC-SENSITIVE-ENDPOINT"
    category = "security"
    severity = "medium"
    title = "Sensitive Endpoint Missing Authorization"
    explanation = (
        "An endpoint with a sensitive path (/delete, /admin, /manage, "
        "/config) is mapped with a *Mapping annotation but lacks an "
        "authorization annotation such as @PreAuthorize, @Secured, or "
        "@RolesAllowed. This could allow unauthorized access to "
        "administrative or destructive operations."
    )
    fix_suggestion = (
        "Add an authorization annotation to the method. For Spring Security: "
        '@PreAuthorize("hasRole(\'ADMIN\')") or @Secured("ROLE_ADMIN"). '
        "For Jakarta EE: @RolesAllowed(\"ADMIN\")."
    )
    languages: List[str] = ["java"]

    _SENSITIVE_PATH = re.compile(
        r"/(?:delete|admin|manage|config)\b",
        re.IGNORECASE,
    )

    _MAPPING_ANNOTATION = re.compile(
        r"@\w*Mapping\b",
        re.IGNORECASE,
    )

    _AUTH_ANNOTATION = re.compile(
        r"@(?:PreAuthorize|Secured|RolesAllowed)\b",
        re.IGNORECASE,
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for sensitive endpoints without authorization."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            has_sensitive_path = False
            has_mapping = False
            has_auth = False
            endpoint_line_num = 0
            endpoint_snippet = ""

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if self._SENSITIVE_PATH.search(content) and self._MAPPING_ANNOTATION.search(content):
                    has_sensitive_path = True
                    has_mapping = True
                    if line_type == "added":
                        endpoint_line_num = line_num
                        endpoint_snippet = content.strip()

                if not (has_sensitive_path and has_mapping):
                    # Check separately
                    if self._SENSITIVE_PATH.search(content):
                        has_sensitive_path = True
                    if self._MAPPING_ANNOTATION.search(content):
                        has_mapping = True
                        if line_type == "added":
                            endpoint_line_num = line_num
                            endpoint_snippet = content.strip()

                if self._AUTH_ANNOTATION.search(content):
                    has_auth = True

                if line_type in ("context", "added"):
                    line_num += 1

            if has_sensitive_path and has_mapping and not has_auth:
                risks.append(
                    self._make_risk(
                        file_path,
                        endpoint_line_num or hunk.get("new_start", 0),
                        endpoint_snippet or "Sensitive endpoint without auth",
                    )
                )

        return risks
