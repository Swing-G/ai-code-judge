"""Tests for the parse_requirements tool."""

import os

import pytest

from ai_code_judge.tools.parse_requirements import (
    detect_ambiguities,
    parse_requirements,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def read_fixture(name: str) -> str:
    path = os.path.join(FIXTURE_DIR, name)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Unit tests for ambiguity detection
# ---------------------------------------------------------------------------


class TestDetectAmbiguities:
    """Tests for the detect_ambiguities function on individual text strings."""

    def test_detects_vague_threshold(self):
        """Should detect '多次' as a vague-threshold ambiguity."""
        text = "系统应在用户多次登录失败后锁定账户"
        results = detect_ambiguities(text)

        assert len(results) >= 1, f"Expected >= 1 ambiguity, got {len(results)}"
        terms = [a.term for a in results]
        assert "多次" in terms, f"'多次' not found in ambiguity terms: {terms}"

        # Verify the specific ambiguity details
        vague = next(a for a in results if a.term == "多次")
        assert "阈值" in vague.issue, f"Issue should mention threshold: {vague.issue}"
        assert len(vague.suggestion) > 0, "Suggestion should not be empty"

    def test_detects_untestable_quality(self):
        """Should detect '保证安全' as an untestable-quality ambiguity."""
        text = "系统应保证安全，防止数据泄露"
        results = detect_ambiguities(text)

        assert len(results) >= 1, f"Expected >= 1 ambiguity, got {len(results)}"
        terms = [a.term for a in results]
        assert "保证安全" in terms, f"'保证安全' not found in ambiguity terms: {terms}"

        vague = next(a for a in results if a.term == "保证安全")
        assert "测试" in vague.issue, f"Issue should mention testability: {vague.issue}"
        assert len(vague.suggestion) > 0, "Suggestion should not be empty"

    def test_detects_vague_time(self):
        """Should detect '快速' as a vague-time ambiguity."""
        text = "系统应快速响应用户请求"
        results = detect_ambiguities(text)

        assert len(results) >= 1, f"Expected >= 1 ambiguity, got {len(results)}"
        terms = [a.term for a in results]
        assert "快速" in terms, f"'快速' not found in ambiguity terms: {terms}"

        vague = next(a for a in results if a.term == "快速")
        assert "时限" in vague.issue, f"Issue should mention time limit: {vague.issue}"
        assert len(vague.suggestion) > 0, "Suggestion should not be empty"

    def test_no_ambiguity_on_clear_text(self):
        """A specific time like '5分钟内' should NOT trigger vague-time ambiguity."""
        text = "密码重置链接应在5分钟内有效"
        results = detect_ambiguities(text)

        # "5分钟内" is concrete — it should not produce a vague-time ambiguity
        terms = [a.term for a in results]
        assert "快速" not in terms, (
            f"'快速' should not appear for concrete time text: {terms}"
        )
        assert "尽快" not in terms
        assert "及时" not in terms
        assert "马上" not in terms
        assert "立即" not in terms

        # But "5分钟" itself is not one of the vague-time trigger words,
        # so it should not produce any vague-time ambiguity at all.
        vague_time_terms = {"快速", "尽快", "及时", "马上", "立即"}
        assert not any(
            a.term in vague_time_terms for a in results
        ), f"Unexpected vague-time ambiguity found: {results}"


# ---------------------------------------------------------------------------
# Integration tests: parse_requirements from a file
# ---------------------------------------------------------------------------


class TestParseRequirementsFile:
    """Tests for parsing requirements from a markdown file."""

    def test_parses_markdown_file_to_requirements(self):
        """Should parse the fixture markdown into exactly 5 requirements."""
        fixture_path = os.path.join(FIXTURE_DIR, "sample-requirements.md")
        result = parse_requirements(source="file", file_path=fixture_path)

        assert "requirements" in result, "Result missing key: requirements"
        assert "summary" in result, "Result missing key: summary"

        reqs = result["requirements"]
        assert len(reqs) == 5, f"Expected 5 requirements, got {len(reqs)}"

        # Check sequential IDs
        for i, req in enumerate(reqs, start=1):
            assert req["id"] == f"REQ-{i}", f"Expected REQ-{i}, got {req['id']}"

        # Check that each requirement has the expected fields
        for req in reqs:
            for key in (
                "id",
                "category",
                "summary",
                "detail",
                "acceptance_criteria",
                "dependencies",
                "ambiguities",
            ):
                assert key in req, f"Requirement {req.get('id')} missing key: {key}"

        # Category classification checks
        # REQ-4 mentions 响应时间 and 并发 -> non-functional
        assert reqs[3]["category"] == "non-functional", (
            f"REQ-4 should be non-functional, got {reqs[3]['category']}"
        )

        # REQ-5 mentions 超时 and 降级 and 异常 -> edge-case
        assert reqs[4]["category"] == "edge-case", (
            f"REQ-5 should be edge-case, got {reqs[4]['category']}"
        )

        # REQ-1 and REQ-3 are functional
        for i in (0, 2):
            assert reqs[i]["category"] == "functional", (
                f"REQ-{i+1} should be functional, got {reqs[i]['category']}"
            )
        # REQ-2 contains "失败" → legitimately classified as edge-case
        assert reqs[1]["category"] in ("functional", "edge-case"), (
            f"REQ-2 unexpected category: {reqs[1]['category']}"
        )

        # Summary checks
        summary = result["summary"]
        assert summary["total_requirements"] == 5
        assert isinstance(summary["ambiguous_count"], int)
        assert isinstance(summary["missing_edge_cases"], list)

    def test_detects_ambiguities_in_file(self):
        """The fixture file contains deliberate ambiguities that should be detected."""
        fixture_path = os.path.join(FIXTURE_DIR, "sample-requirements.md")
        result = parse_requirements(source="file", file_path=fixture_path)

        reqs = result["requirements"]
        summary = result["summary"]

        # At least one requirement should have ambiguities
        all_ambiguities = []
        for req in reqs:
            all_ambiguities.extend(req["ambiguities"])

        assert len(all_ambiguities) > 0, (
            "Expected at least some ambiguities in the fixture, got none"
        )

        # The summary's ambiguous_count should match the total ambiguities found
        assert summary["ambiguous_count"] == len(all_ambiguities), (
            f"Summary ambiguous_count ({summary['ambiguous_count']}) "
            f"does not match total ambiguities ({len(all_ambiguities)})"
        )

        # Collect all ambiguity terms for verification
        all_terms = {a["term"] for a in all_ambiguities}

        # "多次" (vague threshold) should be detected in REQ-2
        assert "多次" in all_terms, (
            f"'多次' should be detected as an ambiguity, "
            f"but only found: {all_terms}"
        )

        # "保证安全" (untestable quality) should be detected in REQ-2
        assert "保证安全" in all_terms, (
            f"'保证安全' should be detected as an ambiguity, "
            f"but only found: {all_terms}"
        )

        # "快速" (vague time) should be detected in REQ-5
        assert "快速" in all_terms, (
            f"'快速' should be detected as an ambiguity, "
            f"but only found: {all_terms}"
        )
