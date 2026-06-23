"""AI Code Judge — MCP Server entry point.

Registers all 5 tools with FastMCP and exposes a ``main()`` entry point
for running the server.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

from ai_code_judge.tools.fetch_diff import fetch_diff
from ai_code_judge.tools.parse_requirements import parse_requirements
from ai_code_judge.tools.scan_risks import scan_risk_patterns
from ai_code_judge.tools.check_tests import check_test_coverage
from ai_code_judge.tools.compare_apis import compare_api_consistency


# ---------------------------------------------------------------------------
# FastMCP server instance
# ---------------------------------------------------------------------------

mcp = FastMCP("ai-code-judge")


# ---------------------------------------------------------------------------
# Tool 1: fetch_diff
# ---------------------------------------------------------------------------

@mcp.tool()
def tool_fetch_diff(
    source: str = "local",
    pr_url: Optional[str] = None,
    local_path: str = ".",
    base_branch: str = "main",
    token: Optional[str] = None,
) -> Dict[str, Any]:
    """获取 Git diff 并解析为结构化 JSON / Fetch and parse a Git diff into structured JSON.

    支持两种数据源（通过 ``source`` 参数选择）：
    - ``local`` — 对本地仓库运行 ``git diff``（默认）
    - ``pr``   — 从 GitHub Pull Request 获取 diff

    Supports two sources (selected via ``source``):
    - ``local`` — run ``git diff`` on a local repository (default)
    - ``pr``   — fetch diff from a GitHub Pull Request

    Parameters
    ----------
    source : str
        数据源类型 / source type: ``"local"`` or ``"pr"``.
    pr_url : str | None
        GitHub PR URL (仅 ``source="pr"`` 时需要 / required for ``source="pr"``).
    local_path : str
        本地仓库路径 / path to the local repository (default ``"."``).
    base_branch : str
        diff 对应的基准分支 / base branch for the diff (default ``"main"``).
    token : str | None
        GitHub API token (用于访问私有仓库 / for accessing private repos).

    Returns
    -------
    dict
        结构化 diff 结果 / structured diff result with keys ``"files"``,
        ``"summary"``, and metadata.
    """
    return fetch_diff(
        source=source,
        pr_url=pr_url,
        local_path=local_path,
        base_branch=base_branch,
        token=token,
    )


# ---------------------------------------------------------------------------
# Tool 2: parse_requirements
# ---------------------------------------------------------------------------

@mcp.tool()
def tool_parse_requirements(
    source: str = "file",
    file_path: Optional[str] = None,
    text: Optional[str] = None,
    pr_url: Optional[str] = None,
) -> Dict[str, Any]:
    """解析需求文档并检测歧义 / Parse requirements docs and detect ambiguities.

    支持三种输入源（通过 ``source`` 参数选择）：
    - ``file`` — 读取本地 Markdown 文件（默认）
    - ``text`` — 直接传入文本内容
    - ``pr``  — 从 GitHub PR 描述中提取

    Supports three input sources (selected via ``source``):
    - ``file`` — read a local Markdown file (default)
    - ``text`` — use directly-provided text
    - ``pr``  — extract from a GitHub PR description

    Parameters
    ----------
    source : str
        输入源类型 / input source: ``"file"``, ``"text"``, or ``"pr"``.
    file_path : str | None
        本地文件路径 (``source="file"`` 时需要 / required for ``source="file"``).
    text : str | None
        原始文本 (``source="text"`` 时需要 / required for ``source="text"``).
    pr_url : str | None
        GitHub PR URL (``source="pr"`` 时需要 / required for ``source="pr"``).

    Returns
    -------
    dict
        结构化需求数据与歧义报告 / structured requirements with ambiguity report.
    """
    return parse_requirements(
        source=source,
        file_path=file_path,
        text=text,
        pr_url=pr_url,
    )


# ---------------------------------------------------------------------------
# Tool 3: scan_risk_patterns
# ---------------------------------------------------------------------------

@mcp.tool()
def tool_scan_risk_patterns(
    diff_json: Dict[str, Any],
    language: str = "java",
    rules: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """扫描结构化 diff 中的风险模式 / Scan a structured diff for risk patterns.

    使用 14 条内置规则检测 Java 和 Python 代码中的安全问题，包括空指针、
    SQL 注入、认证绕过、并发安全、资源泄漏等。

    Runs all 14 built-in rules against every file in the diff to detect
    risks including null pointers, SQL injection, auth bypass, concurrency
    issues, and resource leaks.

    Parameters
    ----------
    diff_json : dict
        结构化 diff 输出 / structured diff output from ``fetch_diff``.
        Must contain a ``"files"`` key.
    language : str
        回退语言（当文件语言为 unknown 时）/ fallback language (default ``"java"``).
    rules : list[str] | None
        要启用的规则类别列表 / optional list of rule categories to enable.

    Returns
    -------
    dict
        风险发现列表和摘要 / list of risk findings with severity/category summaries.
    """
    return scan_risk_patterns(
        diff_json=diff_json,
        language=language,
        rules=rules,
    )


# ---------------------------------------------------------------------------
# Tool 4: check_test_coverage
# ---------------------------------------------------------------------------

@mcp.tool()
def tool_check_test_coverage(
    diff_json: Dict[str, Any],
    repo_path: str = ".",
) -> Dict[str, Any]:
    """检测测试覆盖率 / Check test coverage for methods changed in a diff.

    分析 diff 中新增或修改的方法，找到对应的测试文件，报告哪些方法
    缺少测试覆盖，并给出测试用例建议。

    Analyses added/modified methods in the diff, locates corresponding
    test files, and reports untested methods with suggested test cases.

    Parameters
    ----------
    diff_json : dict
        结构化 diff 输出 / structured diff output from ``fetch_diff``.
        Must contain a ``"files"`` key.
    repo_path : str
        仓库根路径 / path to the repository root (default ``"."``).

    Returns
    -------
    dict
        测试覆盖率报告 / test coverage report with untested methods and suggestions.
    """
    return check_test_coverage(
        diff_json=diff_json,
        repo_path=repo_path,
    )


# ---------------------------------------------------------------------------
# Tool 5: compare_api_consistency
# ---------------------------------------------------------------------------

@mcp.tool()
def tool_compare_api_consistency(
    diff_json: Dict[str, Any],
    api_doc_source: str = "file",
    api_doc_path: Optional[str] = None,
    api_doc_url: Optional[str] = None,
) -> Dict[str, Any]:
    """比对 API 实现与文档的一致性 / Compare API endpoints from code diff against docs.

    从代码 diff 中提取 API 端点定义，与 OpenAPI 文档进行对比，检测端点
    缺失、响应字段不一致和错误码不匹配等问题。

    Extracts API endpoint definitions from a code diff and compares them
    against OpenAPI documentation to surface mismatches in endpoints,
    response fields, and error codes.

    Parameters
    ----------
    diff_json : dict
        结构化 diff 输出 / structured diff output from ``fetch_diff``.
        Must contain a ``"files"`` key.
    api_doc_source : str
        文档源类型 / doc source: ``"file"`` (local YAML/JSON) or ``"url"``.
    api_doc_path : str | None
        本地 OpenAPI 文档路径 (``api_doc_source="file"`` 时需要).
    api_doc_url : str | None
        OpenAPI 文档 URL (``api_doc_source="url"`` 时需要).

    Returns
    -------
    dict
        一致性检查报告 / consistency check report with mismatches and details.
    """
    return compare_api_consistency(
        diff_json=diff_json,
        api_doc_source=api_doc_source,
        api_doc_path=api_doc_path,
        api_doc_url=api_doc_url,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
