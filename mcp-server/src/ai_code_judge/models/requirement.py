"""Requirement-related data models for AI Code Judge."""

from dataclasses import dataclass, field
from typing import List, Literal


@dataclass
class Ambiguity:
    """A detected ambiguity in a requirement's wording."""

    term: str
    issue: str
    suggestion: str


@dataclass
class Requirement:
    """A single structured requirement extracted from a requirements document."""

    id: str
    category: Literal["functional", "non-functional", "edge-case"]
    summary: str
    detail: str = ""
    acceptance_criteria: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    ambiguities: List[Ambiguity] = field(default_factory=list)


@dataclass
class RequirementsSummary:
    """Aggregate summary of all parsed requirements."""

    total_requirements: int = 0
    ambiguous_count: int = 0
    missing_edge_cases: List[str] = field(default_factory=list)
