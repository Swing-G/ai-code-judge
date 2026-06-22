"""Diff-related data models for AI Code Judge."""

from dataclasses import dataclass, field
from typing import List, Literal


@dataclass
class DiffLine:
    """A single line in a diff hunk."""

    type: Literal["context", "added", "removed"]
    content: str


@dataclass
class DiffHunk:
    """A contiguous block of changes within a diff file."""

    old_start: int
    new_start: int
    header: str
    lines: List[DiffLine] = field(default_factory=list)


@dataclass
class DiffFile:
    """A single file changed in the diff."""

    path: str
    status: Literal["added", "modified", "deleted"]
    language: str
    changes: dict = field(default_factory=lambda: {"additions": 0, "deletions": 0})
    hunks: List[DiffHunk] = field(default_factory=list)


@dataclass
class DiffSummary:
    """Aggregate summary of all files in a diff."""

    total_files: int = 0
    total_additions: int = 0
    total_deletions: int = 0
    languages: List[str] = field(default_factory=list)
