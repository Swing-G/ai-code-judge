"""Java concurrency risk rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class SynchronizedOnRequestRule(BaseRule):
    """Detects use of the 'synchronized' keyword in non-test, non-config,
    and non-util files. Thread contention on request threads can degrade
    throughput under load.
    """

    rule_id = "SYNCHRONIZED-ON-REQUEST"
    category = "concurrency"
    severity = "medium"
    title = "Synchronized Block in Request-Handling Code"
    explanation = (
        "The 'synchronized' keyword was found in code that is likely to run "
        "on request-handling threads (i.e., not a test, config, or utility "
        "class). Synchronizing on request threads can cause thread contention "
        "and severely degrade application throughput under load."
    )
    fix_suggestion = (
        "Consider using concurrent data structures (ConcurrentHashMap, "
        "AtomicInteger, etc.), a dedicated thread pool with limited "
        "parallelism, or asynchronous processing instead of synchronizing "
        "on the request thread."
    )
    languages: List[str] = ["java"]

    _SYNCHRONIZED = re.compile(r"\bsynchronized\b")

    _EXCLUDE_PATHS = re.compile(
        r"(?:test|config|util)",
        re.IGNORECASE,
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for synchronized keyword in non-excluded files."""
        if self._EXCLUDE_PATHS.search(file_path):
            return []

        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            lines = hunk.get("lines", [])

            for line in lines:
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if self._SYNCHRONIZED.search(content) and line_type == "added":
                    risks.append(
                        self._make_risk(file_path, line_num, content.strip())
                    )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks
