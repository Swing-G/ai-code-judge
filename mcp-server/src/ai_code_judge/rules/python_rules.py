"""Python-specific risk detection rules."""

import re
from typing import List

from ai_code_judge.rules.base import BaseRule


class BareExceptRule(BaseRule):
    """Detects bare `except:` clauses without a specific exception type.

    A bare except catches all exceptions, including SystemExit and
    KeyboardInterrupt, which can mask bugs and make debugging difficult.
    """

    rule_id = "BARE-EXCEPT"
    category = "security"
    severity = "medium"
    title = "Bare Except Clause Without Exception Type"
    explanation = (
        "A bare `except:` clause catches all exceptions, including "
        "SystemExit and KeyboardInterrupt. This can hide unexpected "
        "errors and make debugging harder. Always specify the exception "
        "type(s) you intend to handle."
    )
    fix_suggestion = (
        "Replace `except:` with `except Exception:` or a more specific "
        "exception type such as `except ValueError:`."
    )
    languages: List[str] = ["python"]

    _BARE_EXCEPT = re.compile(r"^\s*except\s*:")

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for bare except: clauses."""
        if not self.applies_to(language):
            return []

        risks = []
        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if line_type == "added":
                    if self._BARE_EXCEPT.match(content):
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks


class SqlInjectionFStringRule(BaseRule):
    """Detects SQL keywords used inside Python f-strings.

    Embedding SQL in f-strings allows user input to be interpolated
    directly into the query, which is vulnerable to SQL injection.
    """

    rule_id = "SQL-FSTRING-INJECTION"
    category = "security"
    severity = "high"
    title = "SQL Query Built With f-String Interpolation"
    explanation = (
        "A SQL statement is constructed using Python f-string "
        "interpolation (f\"...{var}...\"). This allows user-controlled "
        "values to be injected directly into the SQL query, making the "
        "application vulnerable to SQL injection attacks."
    )
    fix_suggestion = (
        "Use parameterized queries with placeholder syntax supported by "
        "your database driver (e.g., ? for sqlite3, %s for psycopg2, "
        ":name for named parameters). Never embed user input directly "
        "into SQL strings with f-strings, .format(), or % formatting."
    )
    languages: List[str] = ["python"]

    _SQL_KEYWORDS = re.compile(
        r"\b(SELECT|INSERT|UPDATE|DELETE|DROP)\b",
        re.IGNORECASE,
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for f-strings containing SQL keywords."""
        if not self.applies_to(language):
            return []

        risks = []
        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if line_type == "added":
                    has_fstring = 'f"' in content or "f'" in content
                    if has_fstring and self._SQL_KEYWORDS.search(content):
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks


class RequestWithoutTimeoutRule(BaseRule):
    """Detects use of the requests library without an explicit timeout.

    HTTP requests made without a timeout parameter can hang indefinitely,
    causing resource exhaustion and application unavailability.
    """

    rule_id = "REQUEST-NO-TIMEOUT"
    category = "security"
    severity = "medium"
    title = "HTTP Request Without Timeout Parameter"
    explanation = (
        "A call to the requests library (get, post, put, delete, or "
        "patch) is made without specifying a timeout parameter. Without "
        "a timeout, the request may block indefinitely if the remote "
        "server does not respond, leading to thread starvation and "
        "denial of service."
    )
    fix_suggestion = (
        "Always pass a timeout parameter to requests calls, e.g. "
        "`requests.get(url, timeout=30)`. Choose a value appropriate "
        "for the endpoint and set a connect timeout as well if needed: "
        "`timeout=(3.05, 30)`."
    )
    languages: List[str] = ["python"]

    _REQUEST_METHODS = re.compile(
        r"requests\.(get|post|put|delete|patch)\(",
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for requests calls without a timeout parameter."""
        if not self.applies_to(language):
            return []

        risks = []
        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if line_type == "added":
                    if self._REQUEST_METHODS.search(content) and "timeout" not in content:
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks


class MutableDefaultArgRule(BaseRule):
    """Detects mutable default argument values in function definitions.

    Using a mutable value (list or dict) as a default argument in Python
    causes the same object to be shared across all calls, leading to
    unexpected behaviour and subtle bugs.
    """

    rule_id = "MUTABLE-DEFAULT-ARG"
    category = "security"
    severity = "low"
    title = "Mutable Object Used as Default Argument"
    explanation = (
        "A function definition uses a mutable object (list `[]` or dict "
        "`{}`) as a default argument value. Default arguments are "
        "evaluated once at function definition time, so the same mutable "
        "object is shared across all calls. This can cause unexpected "
        "state accumulation and hard-to-debug side effects."
    )
    fix_suggestion = (
        "Use `None` as the default value and create the mutable object "
        "inside the function body: "
        "`def func(items=None): items = items or []`"
    )
    languages: List[str] = ["python"]

    _MUTABLE_DEFAULT = re.compile(
        r"def\s+\w+\(.*=\s*(\[\s*\]|\{\s*\})",
    )

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for mutable default arguments."""
        if not self.applies_to(language):
            return []

        risks = []
        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if line_type == "added":
                    if self._MUTABLE_DEFAULT.search(content):
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks


class OsSystemInjectionRule(BaseRule):
    """Detects os.system() or os.popen() calls with variable concatenation.

    Passing user-controlled input to shell command execution functions
    can lead to command injection, allowing attackers to execute
    arbitrary commands on the host system.
    """

    rule_id = "OS-SYSTEM-INJECTION"
    category = "security"
    severity = "high"
    title = "Command Injection via os.system() or os.popen()"
    explanation = (
        "A call to os.system() or os.popen() uses string concatenation "
        "(+), % formatting, .format(), or f-strings with variables. "
        "If any part of the command string comes from user input, an "
        "attacker can inject additional shell commands, potentially "
        "gaining arbitrary code execution on the host."
    )
    fix_suggestion = (
        "Use the subprocess module with a list of arguments (not a "
        "shell string) and set shell=False: "
        "`subprocess.run([cmd, arg1, arg2], shell=False)`. Avoid "
        "os.system() and os.popen() when the command string includes "
        "any user-controlled data."
    )
    languages: List[str] = ["python"]

    _OS_CALL = re.compile(r"os\.(system|popen)\(")

    _VARIABLE_CONCAT = re.compile(r"\+|%|\.format\(|f[\"']")

    def match(self, hunks: list, file_path: str, language: str) -> list:
        """Scan hunks for os.system/popen with variable concatenation."""
        if not self.applies_to(language):
            return []

        risks = []
        for hunk in hunks:
            line_num = hunk.get("new_start", 0)
            for line in hunk.get("lines", []):
                content = line.get("content", "")
                line_type = line.get("type", "")

                if line_type == "removed":
                    continue

                if line_type == "added":
                    if self._OS_CALL.search(content) and self._VARIABLE_CONCAT.search(content):
                        risks.append(
                            self._make_risk(file_path, line_num, content.strip())
                        )

                if line_type in ("context", "added"):
                    line_num += 1

        return risks
