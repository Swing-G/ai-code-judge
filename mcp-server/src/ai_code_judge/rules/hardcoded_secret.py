"""Rule for detecting hardcoded secrets in source code."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


# Patterns that indicate the value comes from an environment variable or config
_ENV_PATTERNS = [
    r"os\.getenv\s*\(",
    r"process\.env\b",
    r"System\.getenv\s*\(",
    r"\$\{[^}]+\}",
]

_SENSITIVE_ASSIGNMENTS = [
    # password = "..."
    r"""(?ix)
    ^\s*
    (?:password|passwd|pwd)
    \s*[:=]\s*
    ["'][^"']+["']
    """,
    # api_key = "..."
    r"""(?ix)
    ^\s*
    api[_\s]?key
    \s*[:=]\s*
    ["'][^"']+["']
    """,
    # token = sk-... or ghp_... or xox...
    r"""(?ix)
    ^\s*
    (?:token|access_token|auth_token|secret_token)
    \s*[:=]\s*
    ["'](?:sk-|ghp_|xox)[^"']+["']
    """,
    # private_key with BEGIN marker
    r"""(?ix)
    ^\s*
    private[_\s]?key
    \s*[:=]\s*
    ["'].*-----BEGIN[^"']*["']
    """,
]

# Minimum meaningful secret length (value inside quotes)
_MIN_SECRET_LENGTH = 8


class HardcodedSecretRule(BaseRule):
    """Detects hardcoded secrets like passwords, API keys, tokens, and private keys."""

    rule_id = "HARDCODED-SECRET"
    category = "security"
    severity = "high"
    title = "Hardcoded Secret Detected"
    explanation = (
        "A hardcoded secret (password, API key, token, or private key) was found "
        "in the source code. Secrets committed to version control are a serious "
        "security risk — they can be exposed in logs, diffs, and backups."
    )
    fix_suggestion = (
        "Store secrets in environment variables, a secrets manager "
        "(e.g., HashiCorp Vault, AWS Secrets Manager), or a .env file that is "
        "never committed. Use os.getenv() / process.env / System.getenv() to "
        "read them at runtime."
    )
    languages: List[str] = []  # applies to all languages

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for hardcoded secret patterns."""
        risks = []

        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                # Only check added lines
                if line_type != "added":
                    if line_type in ("context",):
                        line_num += 1
                    continue

                # Skip lines that reference environment variables
                if self._is_env_reference(content):
                    line_num += 1
                    continue

                # Check against sensitive assignment patterns
                if self._matches_secret_pattern(content):
                    risks.append(
                        self._make_risk(file_path, line_num, content.strip())
                    )

                line_num += 1

        return risks

    def _is_env_reference(self, content: str) -> bool:
        """Check if the content references an environment variable."""
        for pattern in _ENV_PATTERNS:
            if re.search(pattern, content):
                return True
        return False

    def _matches_secret_pattern(self, content: str) -> bool:
        """Check if the content matches any sensitive assignment pattern."""
        for pattern in _SENSITIVE_ASSIGNMENTS:
            match = re.search(pattern, content, re.IGNORECASE | re.VERBOSE)
            if match:
                # For password/api_key patterns, verify the value is meaningful
                matched_text = match.group(0)
                # Extract the quoted value
                quote_match = re.search(r"""["']([^"']*)["']""", matched_text)
                if quote_match:
                    value = quote_match.group(1)
                    if len(value) < _MIN_SECRET_LENGTH:
                        continue
                return True
        return False
