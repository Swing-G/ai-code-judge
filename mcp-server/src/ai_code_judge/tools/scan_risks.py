"""scan_risk_patterns tool — run all rules against a structured diff.

Wires ALL_RULES (14 rules) into a FastMCP-ready tool that scans every file
in a structured diff and returns risk findings with severity/category summaries.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ai_code_judge.rules import ALL_RULES


def scan_risk_patterns(
    diff_json: Dict[str, Any],
    language: str = "java",
    rules: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan a structured diff for risk patterns using all registered rules.

    Parameters
    ----------
    diff_json : dict
        Structured diff output from :func:`ai_code_judge.tools.fetch_diff.parse_unified_diff`.
        Must contain a ``"files"`` key with a list of per-file dicts, each with
        ``"path"``, ``"language"``, and ``"hunks"``.
    language : str
        Fallback language when a file has ``"unknown"`` language (default ``"java"``).
    rules : list[str] | None
        Optional list of rule categories to filter by (e.g. ``["null_safety"]``).
        When ``None`` all rules are active. Matching is done against the rule's
        ``category`` attribute (hyphens treated as interchangeable with underscores).

    Returns
    -------
    dict
        A dictionary with keys:
        - ``"risks"``: list of risk dicts with sequential ``RISK-1``, ``RISK-2``... IDs
        - ``"summary"``: dict with ``total_risks``, ``high``, ``medium``, ``low``,
          and ``categories_found``
    """
    all_risks: List[Dict[str, Any]] = []
    risk_counter = 0

    # Normalize the rules filter for fuzzy matching (hyphen <-> underscore)
    rule_filter: Optional[List[str]] = None
    if rules is not None:
        rule_filter = [_normalize_cat(r) for r in rules]

    for file_entry in diff_json.get("files", []):
        file_path = file_entry.get("path", "")
        file_lang = file_entry.get("language", "unknown")
        if file_lang == "unknown":
            file_lang = language
        hunks = file_entry.get("hunks", [])

        for rule in ALL_RULES:
            # Language filter
            if not rule.applies_to(file_lang):
                continue

            # Optional category filter
            if rule_filter is not None:
                if _normalize_cat(rule.category) not in rule_filter:
                    continue

            # Run the rule's match method, wrapped in try/except
            try:
                matches = rule.match(hunks, file_path, file_lang)
            except Exception:
                # Swallow per-rule failures so one bad rule does not
                # break the entire scan
                continue

            for risk_dict in matches:
                risk_counter += 1
                # Override the rule's internal ID with a sequential one
                risk_dict["id"] = f"RISK-{risk_counter}"
                all_risks.append(risk_dict)

    # Build summary
    high = sum(1 for r in all_risks if r.get("severity") == "high")
    medium = sum(1 for r in all_risks if r.get("severity") == "medium")
    low = sum(1 for r in all_risks if r.get("severity") == "low")

    categories_found: List[str] = []
    for r in all_risks:
        cat = r.get("category", "")
        if cat and cat not in categories_found:
            categories_found.append(cat)

    return {
        "risks": all_risks,
        "summary": {
            "total_risks": len(all_risks),
            "high": high,
            "medium": medium,
            "low": low,
            "categories_found": categories_found,
        },
    }


def _normalize_cat(category: str) -> str:
    """Normalize a category string: lowercase, hyphens to underscores."""
    return category.lower().replace("-", "_")
