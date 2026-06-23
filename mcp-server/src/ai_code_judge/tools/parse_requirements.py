"""Requirements parsing tool.

Parses markdown requirements documents and detects ambiguities in wording.
Produces structured requirements with ambiguity reports and edge-case analysis.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ai_code_judge.models.requirement import Ambiguity, Requirement, RequirementsSummary

# ---------------------------------------------------------------------------
# Ambiguity detection patterns (5 rules)
# ---------------------------------------------------------------------------
# Each entry is a dict with:
#   pattern   : compiled regex for the trigger word/phrase
#   issue     : description of why this is ambiguous
#   suggestion: template for concrete improvement (use {term} placeholder)
#   qualifiers: (optional) list of terms that, if present later in the text,
#               negate the ambiguity
# ---------------------------------------------------------------------------

AMBIGUITY_PATTERNS: List[Dict[str, Any]] = [
    {
        "name": "vague_time",
        "pattern": re.compile(r"(快速|尽快|及时|马上|立即)"),
        "issue": "缺少具体时限",
        "suggestion": "请明确具体的时间要求，例如\"在{term}后5秒内完成响应\"",
    },
    {
        "name": "vague_threshold",
        "pattern": re.compile(r"(多次|若干|一定次数|若干次)"),
        "issue": "缺少具体阈值",
        "suggestion": "请明确具体的次数阈值，例如\"连续失败5次后锁定账户\"",
    },
    {
        "name": "untestable_quality",
        "pattern": re.compile(r"(保证安全|确保稳定|保障可靠)"),
        "issue": "不可测试的质量属性",
        "suggestion": (
            "请提供可验证的质量标准，例如\"通过SSL/TLS加密传输\""
            "或\"通过ISO 27001安全认证\""
        ),
    },
    {
        "name": "undefined_role",
        "pattern": re.compile(r"(用户)"),
        "issue": "未区分用户角色和权限",
        "suggestion": (
            "请明确用户角色和对应权限，例如\"管理员可审核，普通用户仅查看\""
        ),
        "qualifiers": ["权限", "角色", "管理员"],
    },
    {
        "name": "missing_session",
        "pattern": re.compile(r"(登录后|登录成功)"),
        "issue": "缺少会话管理机制",
        "suggestion": (
            "请明确会话管理方式，例如\"使用JWT token进行会话管理，"
            "token有效期为2小时\""
        ),
        "qualifiers": ["token", "session", "JWT", "Token", "Session", "jwt"],
    },
]

# ---------------------------------------------------------------------------
# Edge-case coverage categories
# ---------------------------------------------------------------------------

EDGE_CASE_CATEGORIES: Dict[str, List[str]] = {
    "空值/空输入处理": ["空", "null", "校验", "验证"],
    "并发请求/重复提交": ["并发", "重复", "幂等"],
    "下游服务失败/超时处理": ["超时", "降级", "熔断"],
    "权限与鉴权": ["权限", "角色", "鉴权"],
    "频率限制/限流": ["频率", "限流"],
    "认证过期/Token失效": ["过期", "失效", "token"],
}

# ---------------------------------------------------------------------------
# Category classification keywords
# ---------------------------------------------------------------------------

NON_FUNCTIONAL_KEYWORDS = [
    "性能", "响应时间", "QPS", "延迟", "并发",
]

EDGE_CASE_KEYWORDS = [
    "异常", "错误", "失败", "超时", "边界",
]


# ---------------------------------------------------------------------------
# Ambiguity detection
# ---------------------------------------------------------------------------

def detect_ambiguities(text: str) -> List[Ambiguity]:
    """Scan *text* for ambiguous wording and return a list of
    :class:`Ambiguity` objects.

    Parameters
    ----------
    text : str
        The requirement text to scan.

    Returns
    -------
    list[Ambiguity]
        Detected ambiguities (may be empty).
    """
    results: List[Ambiguity] = []
    seen_terms: set = set()

    for ap in AMBIGUITY_PATTERNS:
        pattern = ap["pattern"]
        qualifiers: List[str] = ap.get("qualifiers", [])

        for match in pattern.finditer(text):
            term = match.group(1) if match.lastindex else match.group(0)

            # Deduplicate: same term reported only once per requirement
            if term in seen_terms:
                continue

            # For patterns with qualifiers, check that at least one
            # qualifying term appears later in the text
            if qualifiers:
                remaining = text[match.end():]
                if any(q in remaining for q in qualifiers):
                    continue

            seen_terms.add(term)

            suggestion = ap["suggestion"].format(term=term)

            results.append(
                Ambiguity(
                    term=term,
                    issue=ap["issue"],
                    suggestion=suggestion,
                )
            )

    return results


# ---------------------------------------------------------------------------
# Edge-case coverage analysis
# ---------------------------------------------------------------------------

def suggest_missing_edge_cases(all_texts: List[str]) -> List[str]:
    """Check which edge-case categories are missing from the combined
    requirement texts.

    Parameters
    ----------
    all_texts : list[str]
        The full text of every requirement.

    Returns
    -------
    list[str]
        Names of edge-case categories with no keyword match.
    """
    combined = " ".join(all_texts)
    missing: List[str] = []

    for category, keywords in EDGE_CASE_CATEGORIES.items():
        if not any(kw in combined for kw in keywords):
            missing.append(category)

    return missing


# ---------------------------------------------------------------------------
# Category classification
# ---------------------------------------------------------------------------

def _classify_category(text: str) -> str:
    """Return ``"non-functional"``, ``"edge-case"``, or ``"functional"``
    based on keyword presence in *text*.
    """
    for kw in NON_FUNCTIONAL_KEYWORDS:
        if kw in text:
            return "non-functional"
    for kw in EDGE_CASE_KEYWORDS:
        if kw in text:
            return "edge-case"
    return "functional"


# ---------------------------------------------------------------------------
# Markdown parser
# ---------------------------------------------------------------------------

# Matches lines that start a numbered list item, e.g. "1.", "2)", "3、"
_NUMBERED_ITEM_RE = re.compile(r"^\d+[\.\)、]\s+")


def parse_markdown_requirements(markdown_text: str) -> List[Requirement]:
    """Split *markdown_text* into a list of :class:`Requirement` objects.

    Headings (lines starting with ``#``) are skipped.  Numbered list items
    (``1.``, ``2)``, ``3、``, etc.) start a new requirement.

    Parameters
    ----------
    markdown_text : str
        Raw markdown content.

    Returns
    -------
    list[Requirement]
        Parsed requirements with IDs assigned sequentially.
    """
    lines = markdown_text.splitlines()
    requirements: List[Requirement] = []
    current_lines: List[str] = []
    counter = 0

    for line in lines:
        stripped = line.strip()

        # Skip empty lines and heading lines
        if not stripped or stripped.startswith("#"):
            continue

        # Check if this line starts a new numbered item
        if _NUMBERED_ITEM_RE.match(stripped):
            # Save previous requirement if any
            if current_lines:
                counter += 1
                full_text = " ".join(current_lines)
                requirements.append(
                    _build_requirement(counter, full_text)
                )
                current_lines = []

            # Remove the leading number prefix and keep the rest
            content = _NUMBERED_ITEM_RE.sub("", stripped, count=1)
            current_lines.append(content)
        else:
            # Continuation line of the current item
            if current_lines:
                current_lines.append(stripped)

    # Don't forget the last item
    if current_lines:
        counter += 1
        full_text = " ".join(current_lines)
        requirements.append(
            _build_requirement(counter, full_text)
        )

    return requirements


def _build_requirement(index: int, text: str) -> Requirement:
    """Build a :class:`Requirement` from its *index* and full *text*."""
    first_line = text.split("。")[0].split("：")[-1].strip()
    if len(first_line) > 120:
        first_line = first_line[:117] + "..."

    return Requirement(
        id=f"REQ-{index}",
        category=_classify_category(text),
        summary=first_line,
        detail=text,
        acceptance_criteria=[],
        dependencies=[],
        ambiguities=detect_ambiguities(text),
    )


# ---------------------------------------------------------------------------
# Main dispatcher
# ---------------------------------------------------------------------------

def parse_requirements(
    source: str = "file",
    file_path: Optional[str] = None,
    text: Optional[str] = None,
    pr_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Parse requirements from a markdown file, raw text, or PR description.

    Parameters
    ----------
    source : str
        One of ``"file"``, ``"text"``, or ``"pr_description"``.
    file_path : str, optional
        Path to the markdown file (required when ``source="file"``).
    text : str, optional
        Raw markdown text (required when ``source="text"``).
    pr_url : str, optional
        GitHub PR URL (required when ``source="pr_description"``).

    Returns
    -------
    dict
        A dictionary with keys:

        - ``requirements``: list of requirement dicts (see :class:`Requirement`)
        - ``summary``: dict with ``total_requirements``, ``ambiguous_count``,
          and ``missing_edge_cases``

    Raises
    ------
    ValueError
        If required parameters for the chosen *source* are missing.
    FileNotFoundError
        If *file_path* does not exist when ``source="file"``.
    NotImplementedError
        If ``source="pr_description"`` (not yet implemented).
    """
    if source == "file":
        if not file_path:
            raise ValueError("file_path is required when source='file'")
        with open(file_path, "r", encoding="utf-8") as fh:
            markdown_text = fh.read()

    elif source == "text":
        if text is None:
            raise ValueError("text is required when source='text'")
        markdown_text = text

    elif source == "pr_description":
        if not pr_url:
            raise ValueError("pr_url is required when source='pr_description'")
        raise NotImplementedError(
            "PR description parsing is not yet implemented"
        )

    else:
        raise ValueError(
            f"Unknown source: {source!r}. "
            f"Expected 'file', 'text', or 'pr_description'."
        )

    requirements = parse_markdown_requirements(markdown_text)

    # Build summary
    all_texts = [req.detail for req in requirements]
    ambiguous_count = sum(
        len(req.ambiguities) for req in requirements
    )
    missing_edge_cases = suggest_missing_edge_cases(all_texts)

    summary = RequirementsSummary(
        total_requirements=len(requirements),
        ambiguous_count=ambiguous_count,
        missing_edge_cases=missing_edge_cases,
    )

    # Convert dataclasses to dicts for the output
    return {
        "requirements": [
            {
                "id": req.id,
                "category": req.category,
                "summary": req.summary,
                "detail": req.detail,
                "acceptance_criteria": req.acceptance_criteria,
                "dependencies": req.dependencies,
                "ambiguities": [
                    {"term": a.term, "issue": a.issue, "suggestion": a.suggestion}
                    for a in req.ambiguities
                ],
            }
            for req in requirements
        ],
        "summary": {
            "total_requirements": summary.total_requirements,
            "ambiguous_count": summary.ambiguous_count,
            "missing_edge_cases": summary.missing_edge_cases,
        },
    }
