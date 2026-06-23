"""Tests for the MCP server entry point."""

from __future__ import annotations

import os

from ai_code_judge.server import mcp


# ---------------------------------------------------------------------------
# Test: server registers exactly 5 tools
# ---------------------------------------------------------------------------


def test_server_has_five_tools():
    """Verify that the FastMCP server registers all 5 expected tools."""
    expected_tools = {
        "tool_fetch_diff",
        "tool_parse_requirements",
        "tool_scan_risk_patterns",
        "tool_check_test_coverage",
        "tool_compare_api_consistency",
    }
    actual_tools = set(mcp._tool_manager._tools.keys())

    assert actual_tools == expected_tools, (
        f"Expected exactly {expected_tools}, got {actual_tools}"
    )


# ---------------------------------------------------------------------------
# Smoke test: fetch_diff tool accepts local params
# ---------------------------------------------------------------------------


def test_fetch_diff_tool_accepts_local_params():
    """Smoke test: calling fetch_diff with local_path='.' returns a dict
    with 'files' and 'summary' keys.

    Calls the underlying synchronous function through the FastMCP tool
    wrapper's ``.fn`` attribute.
    """
    tool_obj = mcp._tool_manager._tools["tool_fetch_diff"]
    # Access the underlying function; fetch_diff is synchronous
    result = tool_obj.fn(local_path=".", base_branch="master")

    assert isinstance(result, dict), f"Expected dict, got {type(result)}"
    assert "files" in result, f"Expected 'files' key in result, got {list(result.keys())}"
    assert "summary" in result, f"Expected 'summary' key in result, got {list(result.keys())}"
