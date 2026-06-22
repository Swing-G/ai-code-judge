"""Git diff parsing and fetching tools.

Provides:
- parse_unified_diff: parse a unified diff string into structured format
- fetch_diff_local: run git diff on a local repo and parse the result
- fetch_diff: dispatcher for local/PR diff sources
"""

from __future__ import annotations

import os
import subprocess
from typing import Any, Dict, List, Optional

import unidiff

# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

LANGUAGE_MAP: Dict[str, str] = {
    ".java": "java",
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".kt": "kotlin",
    ".xml": "xml",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".sql": "sql",
}


def detect_language(filepath: str) -> str:
    """Return the language string for *filepath* based on its extension."""
    _, ext = os.path.splitext(filepath)
    return LANGUAGE_MAP.get(ext, "unknown")


# ---------------------------------------------------------------------------
# File status
# ---------------------------------------------------------------------------

def _status_from_patch(patch: unidiff.PatchedFile) -> str:
    """Determine the file status from a unidiff PatchedFile."""
    if patch.is_added_file:
        return "added"
    if patch.is_removed_file:
        return "deleted"
    return "modified"


# ---------------------------------------------------------------------------
# Core parser
# ---------------------------------------------------------------------------

def parse_unified_diff(diff_text: str) -> Dict[str, Any]:
    """Parse a unified diff string into the structured format.

    Parameters
    ----------
    diff_text : str
        The raw unified diff output (may be empty).

    Returns
    -------
    dict
        A dictionary with keys:
        - ``files``: list of per-file dictionaries
        - ``summary``: dict with keys ``total_files``, ``total_additions``,
          ``total_deletions``, ``languages``
    """
    if not diff_text or not diff_text.strip():
        return {
            "files": [],
            "summary": {
                "total_files": 0,
                "total_additions": 0,
                "total_deletions": 0,
                "languages": [],
            },
        }

    try:
        patch_set = unidiff.PatchSet.from_string(diff_text)
    except unidiff.errors.UnidiffParseError as exc:
        raise ValueError(f"Failed to parse unified diff: {exc}") from exc
    files: List[Dict[str, Any]] = []
    total_additions = 0
    total_deletions = 0
    languages: List[str] = []

    for patched_file in patch_set:
        path = patched_file.path
        status = _status_from_patch(patched_file)
        language = detect_language(path)

        additions = getattr(patched_file, "added", 0)
        deletions = getattr(patched_file, "removed", 0)

        hunks: List[Dict[str, Any]] = []
        for hunk in patched_file:
            lines: List[Dict[str, str]] = []
            for line in hunk:
                line_type: str
                if line.line_type == "+":
                    line_type = "added"
                elif line.line_type == "-":
                    line_type = "removed"
                else:
                    line_type = "context"
                lines.append({"type": line_type, "content": line.value})

            hunks.append(
                {
                    "old_start": hunk.source_start,
                    "new_start": hunk.target_start,
                    "header": hunk.section_header or "",
                    "lines": lines,
                }
            )

        files.append(
            {
                "path": path,
                "status": status,
                "language": language,
                "changes": {"additions": additions, "deletions": deletions},
                "hunks": hunks,
            }
        )

        total_additions += additions
        total_deletions += deletions
        if language not in languages:
            languages.append(language)

    return {
        "files": files,
        "summary": {
            "total_files": len(files),
            "total_additions": total_additions,
            "total_deletions": total_deletions,
            "languages": languages,
        },
    }


# ---------------------------------------------------------------------------
# Local fetcher
# ---------------------------------------------------------------------------

def fetch_diff_local(
    local_path: str = ".",
    base_branch: str = "main",
) -> Dict[str, Any]:
    """Run ``git diff`` in *local_path* and return parsed result.

    Parameters
    ----------
    local_path : str
        Path to the git repository root (default ``"."``).
    base_branch : str
        The base branch to diff against (default ``"main"``).
        The command executed is ``git diff {base_branch}...HEAD``.

    Returns
    -------
    dict
        Same structured format as :func:`parse_unified_diff`.
    """
    cmd = ["git", "diff", f"{base_branch}...HEAD"]

    try:
        proc = subprocess.run(
            cmd,
            cwd=local_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except (FileNotFoundError, OSError) as exc:
        raise RuntimeError(f"Failed to run git: {exc}") from exc

    if proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        raise RuntimeError(
            f"git diff failed with exit code {proc.returncode}"
            + (f": {stderr}" if stderr else "")
        )

    diff_text = proc.stdout or ""
    return parse_unified_diff(diff_text)


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def fetch_diff(
    source: str = "local",
    pr_url: Optional[str] = None,
    local_path: str = ".",
    base_branch: str = "main",
    token: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch a diff from either a local repo (``source="local"``) or a
    GitHub pull request (``source="pr"`` — not yet implemented).

    Parameters
    ----------
    source : str
        ``"local"`` (default) or ``"pr"``.
    pr_url : str, optional
        GitHub PR URL (required when ``source="pr"``).
    local_path : str
        Path to the local git repository (for ``source="local"``).
    base_branch : str
        Base branch for local diff (for ``source="local"``).
    token : str, optional
        GitHub token (for ``source="pr"``).

    Returns
    -------
    dict
        Structured diff output (see :func:`parse_unified_diff`).

    Raises
    ------
    NotImplementedError
        When ``source="pr"`` (not yet implemented).
    """
    if source == "local":
        return fetch_diff_local(
            local_path=local_path,
            base_branch=base_branch,
        )

    if source == "pr":
        raise NotImplementedError(
            "PR-based diff fetching is not yet implemented. Use source='local'."
        )

    raise ValueError(
        f"Unknown diff source: {source!r}. Expected 'local' or 'pr'."
    )
