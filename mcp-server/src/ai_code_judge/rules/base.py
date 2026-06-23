"""Base class for all risk detection rules."""

from abc import ABC, abstractmethod
from typing import List


class BaseRule(ABC):
    """Abstract base class for risk detection rules.

    Subclasses must define class-level attributes and implement match().
    """

    # Subclasses MUST override these class attributes
    rule_id: str = ""
    category: str = ""
    severity: str = ""  # "high", "medium", or "low"
    title: str = ""
    explanation: str = ""
    fix_suggestion: str = ""
    languages: List[str] = []  # empty means applies to all languages

    def applies_to(self, language: str) -> bool:
        """Return True if this rule applies to the given language.

        An empty languages list means the rule applies to all languages.
        """
        if not self.languages:
            return True
        return language.lower() in [lang.lower() for lang in self.languages]

    def _make_risk(self, file_path: str, line_num: int, snippet: str) -> dict:
        """Build a risk dict from the rule's attributes and match details."""
        return {
            "id": f"RISK-{self.rule_id}",
            "file": file_path,
            "line": line_num,
            "severity": self.severity,
            "category": self.category,
            "title": self.title,
            "snippet": snippet,
            "explanation": self.explanation,
            "rule": self.rule_id,
            "fix_suggestion": self.fix_suggestion,
        }

    @abstractmethod
    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks and return a list of risk dicts.

        Args:
            hunks: List of hunk dicts, each with:
                - old_start: int
                - new_start: int
                - header: str
                - lines: list of {"type": "context|added|removed", "content": str}
            file_path: Path to the file being scanned.
            language: Detected programming language.

        Returns:
            A list of risk dicts (as produced by _make_risk).
        """
        ...
