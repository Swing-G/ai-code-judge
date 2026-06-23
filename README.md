# AI Code Judge -- AI 代码验收官

输入需求文档 + 代码变更，输出结构化验收报告。

## Install

```bash
uvx ai-code-judge-server
```

## Claude Code Configuration

Add to `.claude/mcp.json`:

```json
{
  "mcpServers": {
    "ai-code-judge": {
      "command": "uvx",
      "args": ["ai-code-judge-server"]
    }
  }
}
```

## How to Use

Type `/ai-code-judge` in Claude Code. The assistant will guide you through three phases:

1. **Collect Inputs** -- choose diff source (local repo or GitHub PR), requirements doc, and optional API doc
2. **Execute Analysis** -- 5 MCP tools run automatically: diff parsing, requirement extraction, risk scanning, test coverage check, and API consistency comparison
3. **Generate Report** -- structured Chinese-language acceptance report with merge recommendation, requirement coverage, risk locations, API consistency, test gaps, and prioritized improvements

## Supported Platforms

| Platform          | Integration             | Status |
|-------------------|-------------------------|--------|
| Claude Code       | Custom Slash Command    | Yes    |
| Codex (OpenAI)    | Custom Slash Command    | Yes    |
| Cursor            | Agent Rule              | Yes    |
| VS Code Copilot   | Custom Instruction      | Yes    |
| Continue.dev      | Slash Command            | Yes    |

## Capabilities (5 Analysis Dimensions)

| Dimension                  | What It Does                                                     |
|----------------------------|------------------------------------------------------------------|
| 需求覆盖检查                | Matches requirement items against diff content; flags gaps        |
| 风险规则引擎 (14 rules)     | Scans code for null safety, SQL injection, auth bypass, concurrency, resource leaks, and more |
| 测试缺口分析                | Maps changed methods to test files; reports untested methods with suggested cases |
| 接口一致性                  | Compares API endpoint definitions in diff against OpenAPI docs     |
| 歧义检测                    | Flags vague, untestable, or ambiguous requirements                |

## Supported Languages

- Java
- Python
- JavaScript
- TypeScript
- Go

## Project Structure

```
skill/
├── README.md                          # This file
├── docs/
│   └── superpowers/
│       ├── specs/                     # Design specification
│       └── plans/                     # Implementation plan
├── skills/
│   ├── claude-code/ai-code-judge.md   # Claude Code slash command
│   ├── codex/ai-code-judge.md         # Codex slash command
│   └── cursor/cursor-rule.txt         # Cursor agent rule
└── mcp-server/
    ├── pyproject.toml
    ├── uv.lock
    ├── README.md                      # Dev setup and architecture
    ├── src/ai_code_judge/
    │   ├── __init__.py
    │   ├── server.py                  # FastMCP server entry point (5 tools)
    │   ├── models/                    # Pydantic data models (diff, requirement, report)
    │   ├── rules/                     # 14 risk detection rules
    │   └── tools/                     # 5 MCP tool implementations
    └── tests/
        ├── fixtures/                  # Test fixtures (sample diff, requirements, API doc)
        ├── test_fetch_diff.py         # 14 tests
        ├── test_parse_requirements.py # 6 tests
        ├── test_rules_agnostic.py     # 15 tests
        ├── test_rules_java.py         # 16 tests
        ├── test_rules_python.py       # 11 tests
        ├── test_scan_risks.py         # 4 tests
        ├── test_check_tests.py        # 7 tests
        ├── test_compare_apis.py       # 3 tests
        └── test_server.py             # 2 tests
```

## License

MIT
