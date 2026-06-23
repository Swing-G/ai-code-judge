"""check_test_coverage tool — find untested methods and suggest missing test cases.

Scans a structured diff for added methods, locates corresponding test files,
and reports which methods lack test coverage.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Regex patterns per language to extract method/function names from added lines
# ---------------------------------------------------------------------------

METHOD_PATTERNS: Dict[str, str] = {
    "java": r"(?:public|protected|private)\s+(?:static\s+)?(?:[\w<>\[\]]+\s+)+(\w+)\s*\(",
    "python": r"(?:async\s+)?def\s+(\w+)\s*\(",
    "javascript": r"(?:async\s+)?(?:function\s+(\w+)\s*\(|(\w+)\s*=\s*(?:async\s+)?\()",
    "typescript": r"(?:async\s+)?(?:function\s+(\w+)\s*\(|(\w+)\s*=\s*(?:async\s+)?\()",
    "go": r"func\s+(?:\([^)]*\)\s+)?(\w+)\s*\(",
    "rust": r"fn\s+(\w+)\s*[<(]",
    "kotlin": r"(?:fun\s+(\w+)\s*\()",
}


# ---------------------------------------------------------------------------
# Test file naming conventions per language
# ---------------------------------------------------------------------------

def _java_test_name(class_name: str) -> str:
    return f"{class_name}Test"


def _python_test_name(module_name: str) -> str:
    return f"test_{module_name}"


def _go_test_name(module_name: str) -> str:
    return f"{module_name}_test"


def _kotlin_test_name(class_name: str) -> str:
    return f"{class_name}Test"


TEST_FILE_CONVENTIONS: Dict[str, Any] = {
    "java": _java_test_name,
    "python": _python_test_name,
    "go": _go_test_name,
    "kotlin": _kotlin_test_name,
}


# ---------------------------------------------------------------------------
# Keyword-based suggestions for missing test cases
# ---------------------------------------------------------------------------

SUGGESTION_TEMPLATES: Dict[str, List[str]] = {
    "verify": [
        "test{Method}WithNullInput",
        "test{Method}WithEmptyInput",
        "test{Method}WithInvalidInput",
    ],
    "send": [
        "test{Method}Success",
        "test{Method}WithNullInput",
        "test{Method}WithNetworkError",
    ],
    "get": [
        "test{Method}ReturnsExpected",
        "test{Method}ReturnsNull",
        "test{Method}WithInvalidKey",
    ],
    "set": [
        "test{Method}WithNullValue",
        "test{Method}WithValidValue",
    ],
    "delete": [
        "test{Method}ExistingRecord",
        "test{Method}NonExistingRecord",
    ],
    "create": [
        "test{Method}Success",
        "test{Method}WithMissingFields",
        "test{Method}WithDuplicate",
    ],
    "update": [
        "test{Method}Success",
        "test{Method}NotFound",
        "test{Method}WithInvalidData",
    ],
    "login": [
        "test{Method}Success",
        "test{Method}InvalidCredentials",
        "test{Method}LockedAccount",
    ],
    "logout": [
        "test{Method}Success",
        "test{Method}AlreadyLoggedOut",
    ],
    "register": [
        "test{Method}Success",
        "test{Method}DuplicateUser",
        "test{Method}WeakPassword",
    ],
    "init": [
        "test{Method}DefaultConfig",
        "test{Method}CustomConfig",
    ],
    "close": [
        "test{Method}AfterOpen",
        "test{Method}AlreadyClosed",
    ],
    "parse": [
        "test{Method}ValidInput",
        "test{Method}InvalidInput",
        "test{Method}EmptyInput",
    ],
    "validate": [
        "test{Method}ValidInput",
        "test{Method}InvalidInput",
        "test{Method}NullInput",
    ],
    "process": [
        "test{Method}Success",
        "test{Method}WithError",
    ],
    "fetch": [
        "test{Method}Success",
        "test{Method}NetworkError",
        "test{Method}NotFound",
    ],
    "save": [
        "test{Method}Success",
        "test{Method}WithNullValue",
        "test{Method}DuplicationError",
    ],
    "load": [
        "test{Method}Success",
        "test{Method}FileNotFound",
    ],
    "convert": [
        "test{Method}Success",
        "test{Method}InvalidInput",
    ],
    "build": [
        "test{Method}Success",
        "test{Method}MissingRequiredField",
    ],
    "check": [
        "test{Method}TrueCase",
        "test{Method}FalseCase",
    ],
}


# ---------------------------------------------------------------------------
# Language detection from file path
# ---------------------------------------------------------------------------

EXTENSION_MAP: Dict[str, str] = {
    ".java": "java",
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".kt": "kotlin",
    ".kts": "kotlin",
}


def detect_lang_from_path(file_path: str) -> str:
    """Detect language from a file path based on its extension.

    Parameters
    ----------
    file_path : str
        The file path to analyse.

    Returns
    -------
    str
        The detected language, or ``"unknown"`` if the extension is not recognised.
    """
    _, ext = os.path.splitext(file_path)
    return EXTENSION_MAP.get(ext.lower(), "unknown")


# ---------------------------------------------------------------------------
# Extract added method names from diff hunks
# ---------------------------------------------------------------------------

def extract_added_methods(added_lines: List[str], language: str) -> List[str]:
    """Extract method/function names from a list of added lines using
    language-specific regex.

    Parameters
    ----------
    added_lines : list[str]
        The content of all added lines in hunks for a file.
    language : str
        The programming language (e.g. ``"java"``, ``"python"``).

    Returns
    -------
    list[str]
        Deduplicated list of method names found.
    """
    pattern = METHOD_PATTERNS.get(language)
    if pattern is None:
        return []

    methods: List[str] = []
    seen: set = set()
    compiled = re.compile(pattern)

    for line in added_lines:
        match = compiled.search(line)
        if match:
            # Some patterns have multiple groups (e.g. javascript);
            # take the first non-None group.
            name = None
            for group in match.groups():
                if group is not None:
                    name = group
                    break
            if name and name not in seen:
                seen.add(name)
                methods.append(name)

    return methods


# ---------------------------------------------------------------------------
# Find corresponding test file
# ---------------------------------------------------------------------------

# Directories to search for test files (relative to repo root)
_TEST_SEARCH_ROOTS: List[str] = [
    "src/test",
    "tests",
    "test",
]


def find_test_file(source_file: str, repo_path: str = ".") -> Optional[str]:
    """Locate the test file corresponding to a source file by searching
    common test directories and applying naming conventions.

    Parameters
    ----------
    source_file : str
        Absolute or relative path to the source file.
    repo_path : str
        Root directory of the repository (default ``"."``).

    Returns
    -------
    str | None
        Absolute path to the test file if found, or ``None``.
    """
    # Normalise paths
    source_abs = os.path.abspath(source_file)
    repo_abs = os.path.abspath(repo_path)

    # Determine relative path from repo root
    try:
        source_rel = os.path.relpath(source_abs, repo_abs)
    except ValueError:
        return None

    language = detect_lang_from_path(source_file)
    convention = TEST_FILE_CONVENTIONS.get(language)
    if convention is None:
        return None

    # Derive the base name (without extension) and directory
    base_name = os.path.splitext(os.path.basename(source_rel))[0]
    test_name = convention(base_name)

    # Try with language-specific extensions
    lang_exts: Dict[str, str] = {
        "java": ".java",
        "python": ".py",
        "javascript": ".js",
        "typescript": ".ts",
        "go": ".go",
        "rust": ".rs",
        "kotlin": ".kt",
    }

    ext = lang_exts.get(language, os.path.splitext(source_rel)[1])

    # Search in each test root
    for test_root in _TEST_SEARCH_ROOTS:
        test_dir = os.path.join(repo_abs, test_root)

        # Walk the test root looking for a file with the expected name
        for dirpath, _, filenames in os.walk(test_dir):
            for fname in filenames:
                if fname == test_name + ext or fname == test_name + os.path.splitext(source_rel)[1]:
                    return os.path.abspath(os.path.join(dirpath, fname))

    return None


# ---------------------------------------------------------------------------
# Find tested method names in a test file
# ---------------------------------------------------------------------------

# Regex patterns for test method names in different languages
_TEST_METHOD_PATTERNS: Dict[str, str] = {
    "java": r"(?:public|protected|private)\s+(?:static\s+)?\w+\s+(test\w*|.+Test)\s*\(",
    "python": r"def\s+(test_\w+)\s*\(",
    "javascript": r"(?:it|test)\s*\(\s*['\"](.+?)['\"]",
    "typescript": r"(?:it|test)\s*\(\s*['\"](.+?)['\"]",
    "go": r"func\s+(Test\w+)\s*\(",
    "kotlin": r"@Test\s+(?:fun\s+(\w+)\s*\()",
}


def find_tested_methods(test_file_path: str, language: str) -> List[str]:
    """Scan a test file and extract method names that are being tested.

    Heuristic: looks for test method names that contain the target method
    name (case-insensitive). Returns the inferred *source* method names,
    not the test method names themselves.

    Parameters
    ----------
    test_file_path : str
        Path to the test file.
    language : str
        Programming language of the source/test files.

    Returns
    -------
    list[str]
        Deduplicated list of source method names that appear to be tested.
    """
    pattern = _TEST_METHOD_PATTERNS.get(language)
    if pattern is None:
        return []

    try:
        with open(test_file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except (OSError, IOError):
        return []

    compiled = re.compile(pattern, re.IGNORECASE)
    matches = compiled.findall(content)

    # Each match is a test method name (e.g. "testVerifyCode", "test_login_success")
    # Attempt to extract the source method name by stripping test prefixes
    tested: List[str] = []
    seen: set = set()

    for match in matches:
        test_name = match.strip() if isinstance(match, str) else match[0] if match else ""

        # Strip common test prefixes/suffixes to guess the source method name
        # Java/Kotlin: testVerifyCode -> verifyCode, verifyCodeTest -> verifyCode
        # Python: test_login_success -> login
        inferred = test_name

        # Remove leading "test" (case-insensitive)
        if inferred.lower().startswith("test"):
            inferred = inferred[4:]

        # Remove trailing "Test" (case-insensitive) for Java/Kotlin
        if inferred.lower().endswith("test") and len(inferred) > 4:
            inferred = inferred[:-4]

        # For Python-style test names, take the first underscore-delimited word
        # e.g. test_login_success -> login
        if "_" in inferred:
            inferred = inferred.split("_")[0]

        # Normalise leading capital (e.g. "VerifyCode" -> "verifyCode")
        if inferred and not inferred[0].islower() and len(inferred) > 1:
            inferred = inferred[0].lower() + inferred[1:]

        if inferred and inferred not in seen:
            seen.add(inferred)
            tested.append(inferred)

    return tested


# ---------------------------------------------------------------------------
# Suggest missing test cases
# ---------------------------------------------------------------------------

def suggest_missing_test_cases(method_name: str, language: str) -> List[str]:
    """Generate keyword-based suggestions for test cases that should be
    written for a given method.

    Parameters
    ----------
    method_name : str
        The name of the untested method (e.g. ``"verifyCode"``,
        ``"resendCode"``).
    language : str
        Programming language (influences naming style).

    Returns
    -------
    list[str]
        List of suggested test case name strings.
    """
    lower_name = method_name.lower()
    suggestions: List[str] = []

    for keyword, templates in SUGGESTION_TEMPLATES.items():
        if keyword in lower_name:
            for template in templates:
                # Build a language-appropriate method name
                if language in ("java", "kotlin"):
                    # camelCase method name in test
                    suggested = template.replace("{Method}", method_name[:1].upper() + method_name[1:])
                else:
                    # snake_case method name
                    # Convert camelCase to snake_case for the placeholder
                    snake = re.sub(r"([A-Z])", r"_\1", method_name).lower().lstrip("_")
                    suggested = template.replace("{Method}", snake)

                if suggested not in suggestions:
                    suggestions.append(suggested)

    # Fallback: if no keyword matched, return generic suggestions
    if not suggestions:
        if language in ("java", "kotlin"):
            suggestions = [
                f"test{method_name[:1].upper() + method_name[1:]}Success",
                f"test{method_name[:1].upper() + method_name[1:]}WithNullInput",
                f"test{method_name[:1].upper() + method_name[1:]}EdgeCase",
            ]
        else:
            snake = re.sub(r"([A-Z])", r"_\1", method_name).lower().lstrip("_")
            suggestions = [
                f"test_{snake}_success",
                f"test_{snake}_with_none",
                f"test_{snake}_edge_case",
            ]

    return suggestions


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def check_test_coverage(
    diff_json: Dict[str, Any],
    repo_path: str = ".",
) -> Dict[str, Any]:
    """Analyse test coverage for methods added/modified in a diff.

    For each changed source file, extracts added method names, locates the
    corresponding test file, and reports which methods are untested along
    with suggested test cases.

    Parameters
    ----------
    diff_json : dict
        Structured diff output from
        :func:`~ai_code_judge.tools.fetch_diff.parse_unified_diff`.
        Must contain a ``"files"`` key with a list of per-file dicts, each
        with ``"path"``, ``"language"``, and ``"hunks"``.
    repo_path : str
        Root directory of the repository (default ``"."``).

    Returns
    -------
    dict
        A dictionary with keys:

        - ``"changed_files"``: list of per-file dicts, each with:
          ``"file"``, ``"existing_test"``, ``"test_exists"``,
          ``"added_methods"``, ``"tested_methods"``,
          ``"untested_methods"``, ``"missing_test_cases"``
        - ``"summary"``: dict with ``total_changed_methods``,
          ``tested_methods``, ``untested_methods``, ``coverage_rate``,
          and ``files_without_tests``
    """
    changed_files: List[Dict[str, Any]] = []

    total_added = 0
    total_tested = 0
    total_untested = 0
    files_without_tests = 0

    for file_entry in diff_json.get("files", []):
        file_path = file_entry.get("path", "")
        file_lang = file_entry.get("language", "unknown")

        if file_lang == "unknown":
            file_lang = detect_lang_from_path(file_path)

        # Collect all added lines from hunks
        added_lines: List[str] = []
        for hunk in file_entry.get("hunks", []):
            for line in hunk.get("lines", []):
                if line.get("type") == "added":
                    added_lines.append(line.get("content", ""))

        added_methods = extract_added_methods(added_lines, file_lang)

        if not added_methods:
            # No new methods in this file — skip
            continue

        total_added += len(added_methods)

        # Find test file
        existing_test = find_test_file(file_path, repo_path)

        tested_methods: List[str] = []
        if existing_test:
            tested_methods = find_tested_methods(existing_test, file_lang)

        # Determine untested methods (case-insensitive comparison)
        tested_lower = {m.lower() for m in tested_methods}
        untested_methods = [m for m in added_methods if m.lower() not in tested_lower]

        # Only count tested methods that overlap with added_methods
        overlap = [m for m in added_methods if m.lower() in tested_lower]
        total_tested += len(overlap)
        total_untested += len(untested_methods)

        if not existing_test:
            files_without_tests += 1

        # Build missing test case suggestions
        missing_test_cases: List[str] = []
        for method in untested_methods:
            missing_test_cases.extend(suggest_missing_test_cases(method, file_lang))

        changed_files.append({
            "file": file_path,
            "existing_test": existing_test,
            "test_exists": existing_test is not None,
            "added_methods": added_methods,
            "tested_methods": tested_methods,
            "untested_methods": untested_methods,
            "missing_test_cases": missing_test_cases,
        })

    # Compute coverage rate
    coverage_rate = (
        round(total_tested / total_added, 2) if total_added > 0 else 0.0
    )

    return {
        "changed_files": changed_files,
        "summary": {
            "total_changed_methods": total_added,
            "tested_methods": total_tested,
            "untested_methods": total_untested,
            "coverage_rate": coverage_rate,
            "files_without_tests": files_without_tests,
        },
    }
