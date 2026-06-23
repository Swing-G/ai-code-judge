# ai-code-judge-server -- MCP Server

AI Code Judge MCP server. Provides 5 tools for AI-generated code acceptance review.

## Dev Setup

```bash
cd mcp-server
uv sync
```

## MCP Tools

| Tool                      | Description |
|---------------------------|-------------|
| `tool_fetch_diff`         | Fetch and parse Git diff from local repo or GitHub PR into structured JSON |
| `tool_parse_requirements` | Parse requirement documents (Markdown/text/PR description) and detect ambiguities |
| `tool_scan_risk_patterns` | Scan structured diff for risk patterns using 14 built-in rules |
| `tool_check_test_coverage`| Check test coverage for methods changed in a diff; report untested methods |
| `tool_compare_api_consistency` | Compare API endpoint definitions from diff against OpenAPI documentation |

## Test Command

```bash
uv run pytest tests/ -v
```

78 tests across 9 test modules, all passing.

## Architecture

```
FastMCP Server (server.py)
  |
  ├── tool_fetch_diff
  |     └── tools/fetch_diff.py  ── models/diff.py
  |
  ├── tool_parse_requirements
  |     └── tools/parse_requirements.py  ── models/requirement.py
  |
  ├── tool_scan_risk_patterns
  |     └── tools/scan_risks.py  ── rules/*.py (14 rules)
  |
  ├── tool_check_test_coverage
  |     └── tools/check_tests.py
  |
  └── tool_compare_api_consistency
        └── tools/compare_apis.py
```

- **`server.py`** -- FastMCP server entry point, registers all 5 tools with bilingual docstrings
- **`models/`** -- Pydantic models: `DiffFile`, `DiffHunk`, `DiffSummary`, `Requirement`, `AcceptanceReport`
- **`rules/`** -- 14 risk detection rules (9 Java-specific, 5 Python-specific) with shared base class
- **`tools/`** -- Core tool implementations, each returning `Dict[str, Any]`

## License

MIT
