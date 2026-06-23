"""Tests for the fetch_diff tool."""

import os
from unittest import mock

import pytest

from ai_code_judge.tools.fetch_diff import (
    fetch_diff,
    fetch_diff_local,
    fetch_diff_pr,
    parse_pr_url,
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

    def test_fetch_diff_pr_mode_requires_url(self):
        """PR mode should raise ValueError when pr_url is missing."""
        with pytest.raises(ValueError, match="pr_url is required"):
            fetch_diff(source="pr")

    def test_fetch_diff_local_mode_returns_dict(self):
        """Local mode should return a dict with expected keys."""
        result = fetch_diff(source="local", local_path=".", base_branch="HEAD")
        assert isinstance(result, dict)
        assert "files" in result, "Missing key: files"
        assert "summary" in result, "Missing key: summary"
        for key in ("total_files", "total_additions", "total_deletions", "languages"):
            assert key in result["summary"], f"Missing key in summary: {key}"


# ---------------------------------------------------------------------------
# Task 3: GitHub PR mode
# ---------------------------------------------------------------------------


class TestParsePrUrl:
    """Tests for parse_pr_url — extracting owner/repo/number from GitHub URLs."""

    def test_standard_pr_url(self):
        """Should extract owner, repo, and PR number from a standard GitHub PR URL."""
        owner, repo, number = parse_pr_url(
            "https://github.com/owner/repo/pull/123"
        )
        assert owner == "owner"
        assert repo == "repo"
        assert number == 123

    def test_trailing_slash(self):
        """Should handle a trailing slash in the PR URL."""
        owner, repo, number = parse_pr_url(
            "https://github.com/owner/repo/pull/123/"
        )
        assert owner == "owner"
        assert repo == "repo"
        assert number == 123

    def test_invalid_url_raises_valueerror(self):
        """Should raise ValueError for URLs that don't match the PR pattern."""
        invalid_urls = [
            "https://github.com/owner/repo",
            "https://github.com/owner/repo/issues/123",
            "https://github.com/owner/repo/pull/not-a-number",
            "not-a-url-at-all",
        ]
        for url in invalid_urls:
            with pytest.raises(ValueError, match="Invalid GitHub PR URL"):
                parse_pr_url(url)


class TestFetchDiffPr:
    """Tests for fetch_diff_pr — fetching and parsing GitHub PR diffs."""

    def test_fetch_diff_pr_basic(self):
        """Should fetch a PR diff via the GitHub API and parse it."""
        sample_diff = read_fixture("sample.diff")
        pr_url = "https://github.com/testowner/testrepo/pull/42"

        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.text = sample_diff

        with mock.patch(
            "ai_code_judge.tools.fetch_diff.httpx.Client"
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value
            mock_client.__enter__.return_value.get.return_value = mock_response

            result = fetch_diff_pr(pr_url)

        assert isinstance(result, dict)
        assert "files" in result
        assert "summary" in result
        assert len(result["files"]) == 1
        assert result["files"][0]["path"] == "src/AuthService.java"

        # Verify the correct URL was called
        mock_client.__enter__.return_value.get.assert_called_once_with(
            "https://api.github.com/repos/testowner/testrepo/pulls/42",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )

    def test_fetch_diff_pr_with_token(self):
        """Should include the Authorization header when a token is provided."""
        sample_diff = read_fixture("sample.diff")
        pr_url = "https://github.com/testowner/testrepo/pull/42"
        token = "ghp_fake_token_12345"

        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.text = sample_diff

        with mock.patch(
            "ai_code_judge.tools.fetch_diff.httpx.Client"
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value
            mock_client.__enter__.return_value.get.return_value = mock_response

            fetch_diff_pr(pr_url, token=token)

        mock_client.__enter__.return_value.get.assert_called_once_with(
            "https://api.github.com/repos/testowner/testrepo/pulls/42",
            headers={
                "Accept": "application/vnd.github.v3.diff",
                "Authorization": f"Bearer {token}",
            },
        )

    def test_fetch_diff_pr_404_raises_valueerror(self):
        """Should raise ValueError when GitHub API returns 404."""
        pr_url = "https://github.com/testowner/testrepo/pull/42"

        mock_response = mock.Mock()
        mock_response.status_code = 404

        with mock.patch(
            "ai_code_judge.tools.fetch_diff.httpx.Client"
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value
            mock_client.__enter__.return_value.get.return_value = mock_response

            with pytest.raises(ValueError, match="PR not found"):
                fetch_diff_pr(pr_url)

    def test_fetch_diff_pr_403_raises_valueerror(self):
        """Should raise ValueError when GitHub API returns 403 (rate limit)."""
        pr_url = "https://github.com/testowner/testrepo/pull/42"

        mock_response = mock.Mock()
        mock_response.status_code = 403

        with mock.patch(
            "ai_code_judge.tools.fetch_diff.httpx.Client"
        ) as mock_client_cls:
            mock_client = mock_client_cls.return_value
            mock_client.__enter__.return_value.get.return_value = mock_response

            with pytest.raises(ValueError, match="Rate limit exceeded"):
                fetch_diff_pr(pr_url)
