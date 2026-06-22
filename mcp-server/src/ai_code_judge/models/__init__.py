"""Data models for AI Code Judge."""

from ai_code_judge.models.diff import DiffFile, DiffHunk, DiffLine, DiffSummary
from ai_code_judge.models.report import (
    ApiConsistencySummary,
    ChangedFile,
    Inconsistency,
    Risk,
    RiskSummary,
    TestCoverageSummary,
)
from ai_code_judge.models.requirement import Ambiguity, Requirement, RequirementsSummary

__all__ = [
    # diff
    "DiffFile",
    "DiffHunk",
    "DiffLine",
    "DiffSummary",
    # requirement
    "Ambiguity",
    "Requirement",
    "RequirementsSummary",
    # report
    "ApiConsistencySummary",
    "ChangedFile",
    "Inconsistency",
    "Risk",
    "RiskSummary",
    "TestCoverageSummary",
]
