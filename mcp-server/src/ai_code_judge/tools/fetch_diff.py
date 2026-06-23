"""Git diff parsing and fetching tools.

Provides:
- parse_unified_diff: parse a unified diff string into structured format
- fetch_diff_local: run git diff on a local repo and parse the result
- fetch_diff: dispatcher for local/PR diff sources
"""

from __future__ import annotations

import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple

import httpx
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
# PR URL parser
# ---------------------------------------------------------------------------

_PR_URL_RE = re.compile(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)/?$")


def parse_pr_url(pr_url: str) -> Tuple[str, str, int]:
    """Extract (owner, repo, pr_number) from a GitHub PR URL.

    Parameters
    ----------
    pr_url : str
        A GitHub pull request URL, e.g.
        ``https://github.com/owner/repo/pull/123``.

    Returns
    -------
    tuple[str, str, int]
        A tuple of ``(owner, repo, pr_number)``.

    Raises
    ------
    ValueError
        If *pr_url* does not match the expected GitHub PR URL pattern.
    """
    match = _PR_URL_RE.search(pr_url)
    if not match:
        raise ValueError(
            f"Invalid GitHub PR URL: {pr_url!r}. "
            f"Expected pattern: https://github.com/<owner>/<repo>/pull/<number>"
        )
    return match.group(1), match.group(2), int(match.group(3))


# ---------------------------------------------------------------------------
# PR fetcher
# ---------------------------------------------------------------------------

_GITHUB_API_BASE = "https://api.github.com/repos"


def fetch_diff_pr(pr_url: str, token: Optional[str] = None) -> Dict[str, Any]:
    """Fetch a GitHub PR diff via the API and parse it.

    Parameters
    ----------
    pr_url : str
        GitHub PR URL (e.g. ``https://github.com/owner/repo/pull/123``).
    token : str, optional
        GitHub personal access token for authentication (avoids rate limits).

    Returns
    -------
    dict
        Structured diff output (see :func:`parse_unified_diff`).

    Raises
    ------
    ValueError
        If the PR is not found (404) or the rate limit is exceeded (403),
        or if the URL cannot be parsed.
    """
    owner, repo, pr_number = parse_pr_url(pr_url)

    url = f"{_GITHUB_API_BASE}/{owner}/{repo}/pulls/{pr_number}"
    headers: Dict[str, str] = {"Accept": "application/vnd.github.v3.diff"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    with httpx.Client(timeout=30) as client:
        response = client.get(url, headers=headers)

    if response.status_code == 404:
        raise ValueError(
            f"PR not found: {pr_url!r}. "
            f"The repository or pull request may not exist, "
            f"or may be in a private repository."
        )
    if response.status_code == 403:
        raise ValueError(
            f"Rate limit exceeded for {pr_url!r}. "
            f"Provide a GitHub token or wait before retrying."
        )

    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise ValueError(
            f"GitHub API returned HTTP {exc.response.status_code} "
            f"for {pr_url!r}"
        ) from exc

    diff_text = response.text or ""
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
    GitHub pull request (``source="pr"``).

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
    ValueError
        If *source* is ``"pr"`` but *pr_url* is not provided, or if
        *source* has an unrecognised value.
    """
    if source == "local":
        return fetch_diff_local(
            local_path=local_path,
            base_branch=base_branch,
        )

    if source == "pr":
        if not pr_url:
            raise ValueError(
                "pr_url is required when source='pr'"
            )
        return fetch_diff_pr(pr_url, token=token)

    raise ValueError(
        f"Unknown diff source: {source!r}. Expected 'local' or 'pr'."
    )
