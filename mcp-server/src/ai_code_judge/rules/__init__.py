"""Risk detection rules for AI Code Judge."""

from ai_code_judge.rules.base import BaseRule
from ai_code_judge.rules.hardcoded_secret import HardcodedSecretRule
from ai_code_judge.rules.todo_markers import TodoMarkerRule
from ai_code_judge.rules.null_safety import (
    NullRedisReturnRule,
    NullOptionalGetRule,
    MissingRequestValidationRule,
)
from ai_code_judge.rules.sql import RawSqlConcatRule
from ai_code_judge.rules.auth import PublicSensitiveEndpointRule
from ai_code_judge.rules.concurrency import SynchronizedOnRequestRule
from ai_code_judge.rules.resource_leak import ConnectionNoFinallyRule
from ai_code_judge.rules.python_rules import (
    BareExceptRule,
    SqlInjectionFStringRule,
    RequestWithoutTimeoutRule,
    MutableDefaultArgRule,
    OsSystemInjectionRule,
)

ALL_RULES = [
    HardcodedSecretRule(),
    TodoMarkerRule(),
    NullRedisReturnRule(),
    NullOptionalGetRule(),
    MissingRequestValidationRule(),
    RawSqlConcatRule(),
    PublicSensitiveEndpointRule(),
    SynchronizedOnRequestRule(),
    ConnectionNoFinallyRule(),
    BareExceptRule(),
    SqlInjectionFStringRule(),
    RequestWithoutTimeoutRule(),
    MutableDefaultArgRule(),
    OsSystemInjectionRule(),
]

__all__ = [
    "ALL_RULES",
    "BaseRule",
    "HardcodedSecretRule",
    "TodoMarkerRule",
    "NullRedisReturnRule",
    "NullOptionalGetRule",
    "MissingRequestValidationRule",
    "RawSqlConcatRule",
    "PublicSensitiveEndpointRule",
    "SynchronizedOnRequestRule",
    "ConnectionNoFinallyRule",
    "BareExceptRule",
    "SqlInjectionFStringRule",
    "RequestWithoutTimeoutRule",
    "MutableDefaultArgRule",
    "OsSystemInjectionRule",
]
