"""Tests for the compare_api_consistency tool."""

import os
import pytest

from ai_code_judge.tools.compare_apis import (
    compare_api_consistency,
    extract_endpoints_from_diff,
    extract_return_fields,
    parse_openapi_endpoints,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")
SAMPLE_API_YAML = os.path.join(FIXTURES_DIR, "sample-api.yaml")


def _make_diff_json(files: list[dict]) -> dict:
    """Build a minimal diff_json dict from a list of per-file dicts."""
    return {
        "files": files,
        "summary": {
            "total_files": len(files),
            "total_additions": 0,
            "total_deletions": 0,
            "languages": [],
        },
    }


def _make_file(path: str, language: str, hunks: list[dict]) -> dict:
    """Build a per-file dict mimicking parse_unified_diff output."""
    additions = sum(
        1 for h in hunks for l in h.get("lines", []) if l.get("type") == "added"
    )
    return {
        "path": path,
        "status": "modified",
        "language": language,
        "changes": {"additions": additions, "deletions": 0},
        "hunks": hunks,
    }


def _make_hunk(added_lines: list[str], new_start: int = 40) -> dict:
    """Build a single hunk dict with the given added lines."""
    lines = [{"type": "added", "content": content} for content in added_lines]
    return {
        "old_start": 1,
        "new_start": new_start,
        "header": f"@@ -1,0 +{new_start},{len(added_lines)} @@",
        "lines": lines,
    }


# ---------------------------------------------------------------------------
# Test 1: extract_endpoints_from_diff — Java controller
# ---------------------------------------------------------------------------

def test_extract_endpoints_from_diff_java():
    """Extracts POST /api/auth/phone-login from a Java controller diff."""
    hunks = _make_hunk([
        'public class AuthController {',
        '',
        '    @PostMapping("/api/auth/phone-login")',
        '    public ResponseEntity<Map<String, Object>> phoneLogin(',
        '            @RequestBody PhoneLoginRequest request) {',
        '        // authenticate user',
        '        String token = jwtService.generateToken(user);',
        '        Map<String, Object> result = Map.of(',
        '            "token", token,',
        '            "userId", user.getId(),',
        '            "avatar", user.getAvatar()',
        '        );',
        '        return ResponseEntity.ok(result);',
        '    }',
        '}',
    ])
    file_entry = _make_file("AuthController.java", "java", [hunks])
    diff_json = _make_diff_json([file_entry])

    endpoints = extract_endpoints_from_diff(diff_json)

    assert len(endpoints) == 1
    ep = endpoints[0]
    assert ep["path"] == "/api/auth/phone-login"
    assert ep["method"] == "post"
    assert ep["file"] == "AuthController.java"


# ---------------------------------------------------------------------------
# Test 2: parse_openapi_endpoints — YAML to flat map
# ---------------------------------------------------------------------------

def test_parse_openapi_endpoints():
    """Parses sample-api.yaml into a flat endpoint map."""
    result = parse_openapi_endpoints(SAMPLE_API_YAML)

    assert "/api/auth/phone-login" in result
    ep = result["/api/auth/phone-login"]

    assert "post" in ep
    post_spec = ep["post"]

    # Should have responses key
    assert "responses" in post_spec

    # 200 response fields
    resp_200 = post_spec["responses"]["200"]
    assert "fields" in resp_200
    assert set(resp_200["fields"]) == {"token", "userId", "nickname"}

    # Error status codes present
    assert "400" in post_spec["responses"]
    assert "429" in post_spec["responses"]
    assert "500" in post_spec["responses"]


# ---------------------------------------------------------------------------
# Test 3: compare_api_consistency — response field mismatch
# ---------------------------------------------------------------------------

def test_compare_api_consistency_field_mismatch():
    """Detects that code returns 'avatar' but doc has 'nickname'."""
    hunks = _make_hunk([
        'public class AuthController {',
        '',
        '    @PostMapping("/api/auth/phone-login")',
        '    public ResponseEntity<Map<String, Object>> phoneLogin(',
        '            @RequestBody PhoneLoginRequest request) {',
        '        String token = jwtService.generateToken(user);',
        '        Map<String, Object> result = Map.of(',
        '            "token", token,',
        '            "userId", user.getId(),',
        '            "avatar", user.getAvatar()',
        '        );',
        '        return ResponseEntity.ok(result);',
        '    }',
        '}',
    ])
    file_entry = _make_file("AuthController.java", "java", [hunks])
    diff_json = _make_diff_json([file_entry])

    result = compare_api_consistency(
        diff_json,
        api_doc_source="file",
        api_doc_path=SAMPLE_API_YAML,
        api_doc_url=None,
    )

    # Should find at least one inconsistency
    assert len(result["inconsistencies"]) >= 1

    # The first inconsistency should be about the response fields
    inc = result["inconsistencies"][0]
    assert inc["endpoint"] == "post /api/auth/phone-login"
    assert inc["type"] == "response_mismatch"

    # code_only should contain "avatar" (in code but not doc)
    assert "avatar" in inc["diff"]["code_only"]

    # doc_only should contain "nickname" (in doc but not code)
    assert "doc_only" in inc["diff"]
    assert "nickname" in inc["diff"]["doc_only"]

    # Summary
    summary = result["summary"]
    assert summary["endpoints_in_diff"] >= 1
    assert summary["inconsistent"] >= 1
    assert "response_mismatch" in summary["issues"]
