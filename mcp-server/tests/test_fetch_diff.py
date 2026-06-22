"""Tests for the fetch_diff tool."""

import os
import pytest

from ai_code_judge.tools.fetch_diff import (
    fetch_diff,
    fetch_diff_local,
    parse_unified_diff,
)


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def read_fixture(name: str) -> str:
    path = os.path.join(FIXTURE_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class TestParseUnifiedDiff:
    """Tests for the core diff parser."""

    def test_parses_sample_diff_file_count(self):
        """The sample diff should contain exactly 1 file."""
        diff_text = read_fixture("sample.diff")
        result = parse_unified_diff(diff_text)
        files = result["files"]
        assert len(files) == 1, f"Expected 1 file, got {len(files)}"

    def test_parses_hunk_lines(self):
        """The sample diff hunks should have the correct number of lines."""
        diff_text = read_fixture("sample.diff")
        result = parse_unified_diff(diff_text)
        file_ = result["files"][0]
        assert len(file_["hunks"]) == 1, f"Expected 1 hunk, got {len(file_['hunks'])}"

        hunk = file_["hunks"][0]
        line_types = [line["type"] for line in hunk["lines"]]

        # Should have added, removed, and context lines
        assert "added" in line_types, "Expected at least one added line"
        assert "removed" in line_types, "Expected at least one removed line"
        assert "context" in line_types, "Expected context lines"

        # Verify change counts
        changes = file_["changes"]
        assert changes["additions"] == 3, f"Expected 3 additions, got {changes['additions']}"
        assert changes["deletions"] == 1, f"Expected 1 deletion, got {changes['deletions']}"

    def test_detects_java_language(self):
        """The sample diff should detect Java from the file extension."""
        diff_text = read_fixture("sample.diff")
        result = parse_unified_diff(diff_text)
        file_ = result["files"][0]
        assert file_["language"] == "java", f"Expected 'java', got {file_['language']}"

    def test_empty_diff_returns_empty_files(self):
        """An empty diff string should return an empty files list and zero summary."""
        result = parse_unified_diff("")
        assert result["files"] == [], f"Expected empty files, got {result['files']}"
        assert result["summary"]["total_files"] == 0
        assert result["summary"]["total_additions"] == 0
        assert result["summary"]["total_deletions"] == 0
        assert result["summary"]["languages"] == []


class TestFetchDiffLocal:
    """Tests for the local git diff fetcher."""

    def test_fetch_diff_local_runs(self):
        """fetch_diff_local should run without error on the current repo."""
        result = fetch_diff_local(local_path=".", base_branch="HEAD")
        assert "files" in result
        assert "summary" in result
        assert isinstance(result["files"], list)


class TestFetchDiffDispatcher:
    """Tests for the fetch_diff dispatcher function."""

    def test_fetch_diff_pr_mode_raises_not_implemented(self):
        """PR mode should raise NotImplementedError for now."""
        with pytest.raises(NotImplementedError):
            fetch_diff(source="pr")

    def test_fetch_diff_local_mode_returns_dict(self):
        """Local mode should return a dict with expected keys."""
        result = fetch_diff(source="local", local_path=".", base_branch="HEAD")
        assert isinstance(result, dict)
        assert "files" in result, "Missing key: files"
        assert "summary" in result, "Missing key: summary"
        for key in ("total_files", "total_additions", "total_deletions", "languages"):
            assert key in result["summary"], f"Missing key in summary: {key}"
