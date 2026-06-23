"""Risk detection rules for AI Code Judge."""

from ai_code_judge.rules.base import BaseRule
from ai_code_judge.rules.hardcoded_secret import HardcodedSecretRule
from ai_code_judge.rules.todo_markers import TodoMarkerRule

ALL_RULES = [HardcodedSecretRule(), TodoMarkerRule()]

__all__ = ["ALL_RULES", "BaseRule", "HardcodedSecretRule", "TodoMarkerRule"]
