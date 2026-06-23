"""Rule for detecting TODO/FIXME/HACK markers in added code."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule

_TODO_PATTERN = re.compile(
    r"\b(TODO|FIXME|HACK|XXX|WORKAROUND)\b",
    re.IGNORECASE,
)


class TodoMarkerRule(BaseRule):
    """Detects TODO, FIXME, HACK, XXX, and WORKAROUND markers in added lines."""

    rule_id = "TODO-MARKER"
    category = "maintainability"
    severity = "medium"
    title = "Code Marker Detected"
    explanation = (
        "A TODO, FIXME, HACK, XXX, or WORKAROUND marker was found in newly "
        "added code. These markers often indicate incomplete work, technical "
        "debt, or temporary fixes that should be addressed before merging."
    )
    fix_suggestion = (
        "Either resolve the issue before merging, or create a tracking ticket "
        "and reference it in the comment. Remove temporary markers that are no "
        "longer relevant."
    )
    languages: List[str] = []  # applies to all languages

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for TODO/FIXME/HACK markers in added lines only."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                # Only check added lines (skip context and removed)
                if line_type != "added":
                    if line_type in ("context",):
                        line_num += 1
                    continue

                # Check for TODO/FIXME/HACK/XXX/WORKAROUND markers
                if _TODO_PATTERN.search(content):
                    risks.append(
                        self._make_risk(file_path, line_num, content.strip())
                    )

                line_num += 1

        return risks
