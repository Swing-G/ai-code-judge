"""compare_api_consistency tool — detect endpoint and response field mismatches.

Compares API endpoint definitions found in a code diff against an OpenAPI
documentation source to surface inconsistencies in endpoint existence,
response fields, and error codes.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import yaml


# ---------------------------------------------------------------------------
# Regex patterns for endpoint detection per language
# ---------------------------------------------------------------------------

# Java Spring annotations: @GetMapping, @PostMapping, @PutMapping,
# @DeleteMapping, @PatchMapping, and the generic @RequestMapping with
# optional ``method = RequestMethod.XXX``.
_JAVA_ANNOTATION_RE = re.compile(
    r"@(GetMapping|PostMapping|PutMapping|DeleteMapping"
    r"|PatchMapping|RequestMapping)\s*\(([^)]*)\)",
    re.IGNORECASE | re.DOTALL,
)

_JAVA_METHOD_FROM_NAME: Dict[str, str] = {
    "getmapping": "get",
    "postmapping": "post",
    "putmapping": "put",
    "deletemapping": "delete",
    "patchmapping": "patch",
}

_JAVA_REQUESTMETHOD_RE = re.compile(r"RequestMethod\.(\w+)", re.IGNORECASE)

# Python Flask / FastAPI / Blueprint routes:
#   @app.get("/path"), @router.post("/path"), @bp.delete("/path")
_PYTHON_ROUTE_RE = re.compile(
    r"@(?:\w+\.)?(get|post|put|delete|patch)\s*\(\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)

# Express.js routes:
#   app.get("/path"), router.post("/path")
_EXPRESS_ROUTE_RE = re.compile(
    r"(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)

# Map.of(...) for Java return-field extraction
_MAP_OF_START_RE = re.compile(r"Map\.of\s*\(")

# String literal extractor
_STRING_LITERAL_RE = re.compile(r'"([^"]*)"')


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def extract_endpoints_from_diff(
    diff_json: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Extract API endpoint definitions from a structured diff.

    Scans every file in *diff_json* for HTTP route annotations (Java Spring,
    Python decorators, Express.js calls) and returns a flat list of endpoint
    descriptors.

    Parameters
    ----------
    diff_json : dict
        Structured diff output from :func:`ai_code_judge.tools.fetch_diff.parse_unified_diff`.

    Returns
    -------
    list[dict]
        Each entry has keys ``path`` (str), ``method`` (lowercase str),
        and ``file`` (str).
    """
    endpoints: List[Dict[str, Any]] = []

    for file_entry in diff_json.get("files", []):
        file_path = file_entry.get("path", "")
        language = file_entry.get("language", "unknown")
        hunks = file_entry.get("hunks", [])

        # Collect all added lines for this file into one string so that
        # multi-line annotations are captured by a single regex pass.
        added_lines: List[str] = []
        for hunk in hunks:
            for line in hunk.get("lines", []):
                if line.get("type") == "added":
                    added_lines.append(line.get("content", ""))

        if not added_lines:
            continue

        joined = "\n".join(added_lines)

        if language == "java":
            _extract_java_endpoints(joined, file_path, endpoints)
        elif language == "python":
            _extract_python_endpoints(joined, file_path, endpoints)
        elif language in ("javascript", "typescript"):
            _extract_express_endpoints(joined, file_path, endpoints)

    return endpoints


def extract_return_fields(
    language: str,
    diff_json: Dict[str, Any],
) -> Dict[str, List[str]]:
    """Extract return-field names from code in the diff.

    For Java, looks for ``Map.of("field", ...)`` patterns.  For Python,
    looks for dict-literal return values.  For JavaScript / TypeScript,
    looks for object-literal arguments in ``res.json({...})`` calls.

    Parameters
    ----------
    language : str
        The primary language to scan (``"java"``, ``"python"``, etc.).
    diff_json : dict
        Structured diff output.

    Returns
    -------
    dict[str, list[str]]
        Mapping from endpoint path (e.g. ``"/api/auth/phone-login"``) to a
        list of return-field names found in the code.
    """
    result: Dict[str, List[str]] = {}

    for file_entry in diff_json.get("files", []):
        file_path = file_entry.get("path", "")
        file_lang = file_entry.get("language", "unknown")
        if file_lang != language:
            continue
        hunks = file_entry.get("hunks", [])

        added_lines: List[str] = []
        for hunk in hunks:
            for line in hunk.get("lines", []):
                if line.get("type") == "added":
                    added_lines.append(line.get("content", ""))

        if not added_lines:
            continue

        joined = "\n".join(added_lines)

        # Find endpoints in this file so we know which path to key by
        file_endpoints: List[Dict[str, Any]] = []
        if language == "java":
            _extract_java_endpoints(joined, file_path, file_endpoints)
        elif language == "python":
            _extract_python_endpoints(joined, file_path, file_endpoints)
        elif language in ("javascript", "typescript"):
            _extract_express_endpoints(joined, file_path, file_endpoints)

        # Extract return fields
        fields: List[str] = []
        if language == "java":
            fields = _extract_java_fields(joined)
        elif language == "python":
            fields = _extract_python_fields(joined)
        elif language in ("javascript", "typescript"):
            fields = _extract_express_fields(joined)

        # Associate fields with each endpoint found in this file
        for ep in file_endpoints:
            result[ep["path"]] = fields

    return result


def parse_openapi_endpoints(api_doc_path: str) -> Dict[str, Any]:
    """Parse an OpenAPI YAML file into a flat endpoint map.

    Parameters
    ----------
    api_doc_path : str
        Path to an OpenAPI 3.x YAML specification file.

    Returns
    -------
    dict
        A dictionary of the form::

            {
                "/path": {
                    "get": {
                        "responses": {
                            "200": {"fields": ["id", "name"]},
                            "400": {"fields": []},
                        }
                    }
                }
            }
    """
    with open(api_doc_path, "r", encoding="utf-8") as fh:
        spec = yaml.safe_load(fh)

    result: Dict[str, Any] = {}

    for path, methods in spec.get("paths", {}).items():
        result[path] = {}
        for method, details in methods.items():
            if method in ("parameters", "servers", "summary", "description"):
                continue  # path-level metadata, not an HTTP method

            entry: Dict[str, Any] = {"responses": {}}

            for status, response in details.get("responses", {}).items():
                fields: List[str] = []
                content = response.get("content", {})
                for _media_type, media_spec in content.items():
                    schema = media_spec.get("schema", {})
                    props = schema.get("properties", {})
                    fields = list(props.keys())
                entry["responses"][status] = {"fields": fields}

            result[path][method] = entry

    return result


def compare_api_consistency(
    diff_json: Dict[str, Any],
    api_doc_source: str = "file",
    api_doc_path: Optional[str] = None,
    api_doc_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare endpoint definitions in a code diff against API documentation.

    Parameters
    ----------
    diff_json : dict
        Structured diff output.
    api_doc_source : str
        ``"file"`` (default) or ``"url"``.
    api_doc_path : str, optional
        Path to the OpenAPI YAML file (required when *api_doc_source* is
        ``"file"``).
    api_doc_url : str, optional
        URL of the OpenAPI specification (required when *api_doc_source* is
        ``"url"``).

    Returns
    -------
    dict
        A dictionary with keys:

        - ``inconsistencies``: list of inconsistency dicts, each with
          ``endpoint``, ``type``, ``severity``, ``code_returns``,
          ``doc_returns``, ``diff``, and ``suggestion``.
        - ``summary``: dict with ``endpoints_in_diff``, ``consistent``,
          ``inconsistent``, and ``issues``.
    """
    # --- Load API documentation ------------------------------------------------
    if api_doc_source == "file":
        if not api_doc_path:
            return {
                "inconsistencies": [],
                "summary": {
                    "error": "api_doc_path is required when api_doc_source='file'",
                },
            }
        api_endpoints = parse_openapi_endpoints(api_doc_path)
    elif api_doc_source == "url":
        if not api_doc_url:
            return {
                "inconsistencies": [],
                "summary": {
                    "error": "api_doc_url is required when api_doc_source='url'",
                },
            }
        api_endpoints = _parse_openapi_from_url(api_doc_url)
    else:
        return {
            "inconsistencies": [],
            "summary": {
                "error": f"Unknown api_doc_source: {api_doc_source!r}",
            },
        }

    # --- Extract endpoints from diff -------------------------------------------
    diff_endpoints = extract_endpoints_from_diff(diff_json)

    # --- Determine primary language --------------------------------------------
    language = _detect_primary_language(diff_json)

    # --- Extract return fields from code ---------------------------------------
    code_returns = extract_return_fields(language, diff_json)

    # --- Compare -----------------------------------------------------------------
    inconsistencies: List[Dict[str, Any]] = []

    for ep in diff_endpoints:
        path = ep["path"]
        method = ep["method"]
        endpoint_key = f"{method} {path}"

        # ---- Missing endpoint in docs -----------------------------------------
        if path not in api_endpoints or method not in api_endpoints.get(path, {}):
            inconsistencies.append(
                {
                    "endpoint": endpoint_key,
                    "type": "missing_endpoint",
                    "severity": "high",
                    "code_returns": sorted(code_returns.get(path, [])),
                    "doc_returns": [],
                    "diff": {"code_only": [], "doc_only": []},
                    "suggestion": (
                        f"Add {method.upper()} {path} to the API documentation."
                    ),
                }
            )
            continue

        doc_spec = api_endpoints[path][method]
        doc_200_fields = set(
            doc_spec.get("responses", {}).get("200", {}).get("fields", [])
        )
        code_fields = set(code_returns.get(path, []))

        # ---- Response field mismatch ------------------------------------------
        if code_fields != doc_200_fields:
            code_only = sorted(code_fields - doc_200_fields)
            doc_only = sorted(doc_200_fields - code_fields)

            inconsistencies.append(
                {
                    "endpoint": endpoint_key,
                    "type": "response_mismatch",
                    "severity": "high" if code_only else "medium",
                    "code_returns": sorted(code_fields),
                    "doc_returns": sorted(doc_200_fields),
                    "diff": {
                        "code_only": code_only,
                        "doc_only": doc_only,
                    },
                    "suggestion": _build_suggestion(code_only, doc_only),
                }
            )

        # ---- Error-code comparison (non-exhaustive) ---------------------------
        doc_error_codes = set(doc_spec.get("responses", {}).keys()) - {"200"}
        # We don't have code-side error info in the current implementation,
        # so skip this for now.  Future work could parse exception handlers.

    # --- Summary ---------------------------------------------------------------
    consistent = len(diff_endpoints) - len(inconsistencies)
    issues: Dict[str, int] = {}
    for inc in inconsistencies:
        t = inc["type"]
        issues[t] = issues.get(t, 0) + 1

    return {
        "inconsistencies": inconsistencies,
        "summary": {
            "endpoints_in_diff": len(diff_endpoints),
            "consistent": consistent,
            "inconsistent": len(inconsistencies),
            "issues": issues,
        },
    }


# ---------------------------------------------------------------------------
# Internal helpers — endpoint extraction per language
# ---------------------------------------------------------------------------

def _extract_java_endpoints(
    joined: str, file_path: str, endpoints: List[Dict[str, Any]]
) -> None:
    """Find Java Spring endpoint annotations in *joined* and append to
    *endpoints*."""
    for match in _JAVA_ANNOTATION_RE.finditer(joined):
        annotation_name = match.group(1).lower()
        params = match.group(2)

        # Determine HTTP method
        if annotation_name == "requestmapping":
            method_match = _JAVA_REQUESTMETHOD_RE.search(params)
            method = (
                method_match.group(1).lower() if method_match else "get"
            )
        else:
            method = _JAVA_METHOD_FROM_NAME.get(annotation_name, "get")

        # Extract path — first quoted string in params
        path_match = _STRING_LITERAL_RE.search(params)
        if not path_match:
            continue

        endpoints.append(
            {
                "path": path_match.group(1),
                "method": method,
                "file": file_path,
            }
        )


def _extract_python_endpoints(
    joined: str, file_path: str, endpoints: List[Dict[str, Any]]
) -> None:
    """Find Python route decorators in *joined*."""
    for match in _PYTHON_ROUTE_RE.finditer(joined):
        endpoints.append(
            {
                "path": match.group(2),
                "method": match.group(1).lower(),
                "file": file_path,
            }
        )


def _extract_express_endpoints(
    joined: str, file_path: str, endpoints: List[Dict[str, Any]]
) -> None:
    """Find Express.js route calls in *joined*."""
    for match in _EXPRESS_ROUTE_RE.finditer(joined):
        endpoints.append(
            {
                "path": match.group(2),
                "method": match.group(1).lower(),
                "file": file_path,
            }
        )


# ---------------------------------------------------------------------------
# Internal helpers — return-field extraction per language
# ---------------------------------------------------------------------------

def _extract_java_fields(joined: str) -> List[str]:
    """Extract return-field names from ``Map.of(...)`` calls in Java code."""
    map_match = _MAP_OF_START_RE.search(joined)
    if not map_match:
        return []

    # Grab everything from Map.of( to the matching );
    remaining = joined[map_match.start():]
    end_match = re.search(r"\);", remaining)
    block = remaining[: end_match.end()] if end_match else remaining

    # Extract quoted strings — Map.of alternates key, value
    strings = _STRING_LITERAL_RE.findall(block)
    # Keys are at even positions (0, 2, 4, ...)
    keys = [strings[i] for i in range(0, len(strings), 2)]
    return keys


def _extract_python_fields(joined: str) -> List[str]:
    """Extract return-field names from Python dict literals.

    Looks for patterns like ``{"field": value, ...}`` near return statements.
    """
    fields: List[str] = []
    # Simple heuristic: find quoted strings that look like dict keys in
    # return / jsonify / Response blocks.
    return_match = re.search(
        r"return\s+(?:jsonify\()?\s*\{([^}]+)\}", joined, re.DOTALL
    )
    if return_match:
        body = return_match.group(1)
        # Extract keys — the part before the colon
        for key_match in re.finditer(r"['\"]([^'\"]+)['\"]\s*:", body):
            fields.append(key_match.group(1))
    return fields


def _extract_express_fields(joined: str) -> List[str]:
    """Extract return-field names from ``res.json({...})`` calls."""
    fields: List[str] = []
    json_match = re.search(r"res\.json\s*\(\s*\{([^}]+)\}", joined, re.DOTALL)
    if json_match:
        body = json_match.group(1)
        for key_match in re.finditer(r"(\w+)\s*:", body):
            fields.append(key_match.group(1))
    return fields


# ---------------------------------------------------------------------------
# Internal helpers — OpenAPI
# ---------------------------------------------------------------------------

def _parse_openapi_from_url(api_doc_url: str) -> Dict[str, Any]:
    """Download and parse an OpenAPI YAML file from a URL."""
    try:
        import httpx
    except ImportError:
        return {
            "_error": "httpx is required to fetch API docs from a URL"
        }

    with httpx.Client(timeout=30) as client:
        response = client.get(api_doc_url)
        response.raise_for_status()
        spec = yaml.safe_load(response.text)

    result: Dict[str, Any] = {}
    for path, methods in spec.get("paths", {}).items():
        result[path] = {}
        for method, details in methods.items():
            if method in ("parameters", "servers", "summary", "description"):
                continue
            entry: Dict[str, Any] = {"responses": {}}
            for status, response in details.get("responses", {}).items():
                fields: List[str] = []
                content = response.get("content", {})
                for _mt, ms in content.items():
                    props = ms.get("schema", {}).get("properties", {})
                    fields = list(props.keys())
                entry["responses"][status] = {"fields": fields}
            result[path][method] = entry
    return result


# ---------------------------------------------------------------------------
# Internal helpers — misc
# ---------------------------------------------------------------------------

def _detect_primary_language(diff_json: Dict[str, Any]) -> str:
    """Return the most common language across files in the diff."""
    languages = diff_json.get("summary", {}).get("languages", [])
    if not languages:
        # Fallback: iterate files
        langs: Dict[str, int] = {}
        for fe in diff_json.get("files", []):
            lang = fe.get("language", "unknown")
            if lang != "unknown":
                langs[lang] = langs.get(lang, 0) + 1
        if langs:
            return max(langs, key=lambda k: langs[k])
        return "unknown"
    return languages[0]


def _build_suggestion(code_only: List[str], doc_only: List[str]) -> str:
    """Build a human-readable suggestion for a response-mismatch."""
    parts: List[str] = []
    if code_only:
        parts.append(
            f"Fields in code but not in docs: {', '.join(code_only)}. "
            f"Either update the API docs or remove unused fields."
        )
    if doc_only:
        parts.append(
            f"Fields in docs but not in code: {', '.join(doc_only)}. "
            f"Implement missing fields or update the docs."
        )
    return " ".join(parts)
