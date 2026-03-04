"""
Tests for the changelog generator.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.diff.changelog import (
    ChangelogGenerator,
    generate_changelog,
    compare_memos,
    _summarize
)


class TestChangelogGenerator:
    """Test cases for ChangelogGenerator."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize generator for each test."""
        self.generator = ChangelogGenerator()

    def test_generate_returns_expected_structure(self, sample_v1_memo):
        """Test that generate returns expected structure."""
        v2_memo = {**sample_v1_memo, "version": "v2", "company_name": "Updated Name"}
        changes = [
            {
                "field": "company_name",
                "type": "overwritten",
                "old_value": "ABC Fire",
                "new_value": "Updated Name"
            }
        ]

        changelog = self.generator.generate(sample_v1_memo, v2_memo, changes)

        assert "version_info" in changelog
        assert "summary" in changelog
        assert "changes" in changelog
        assert "statistics" in changelog
        assert "impact_assessment" in changelog

    def test_version_info(self, sample_v1_memo):
        """Test version info is correct."""
        v2_memo = {**sample_v1_memo, "version": "v2"}
        changes = []

        changelog = self.generator.generate(sample_v1_memo, v2_memo, changes)

        assert changelog["version_info"]["from_version"] == "v1"
        assert changelog["version_info"]["to_version"] == "v2"
        assert changelog["version_info"]["account_id"] == sample_v1_memo["account_id"]
        assert "generated_at" in changelog["version_info"]

    def test_summary_no_changes(self):
        """Test summary with no changes."""
        v1 = {"account_id": "test", "version": "v1"}
        v2 = {"account_id": "test", "version": "v2"}
        changes = []

        changelog = self.generator.generate(v1, v2, changes)

        assert "No significant changes" in changelog["summary"]

    def test_summary_with_changes(self):
        """Test summary with various change types."""
        changes = [
            {"field": "company_name", "type": "overwritten"},
            {"field": "services", "type": "merged"},
            {"field": "notes", "type": "appended"}
        ]

        summary = self.generator._generate_summary(changes)

        assert "updated" in summary.lower() or "overwritten" in summary.lower()

    def test_format_changes(self):
        """Test change formatting."""
        changes = [
            {
                "field": "company_name",
                "type": "overwritten",
                "old_value": "Old",
                "new_value": "New",
                "reason": "Updated in onboarding"
            }
        ]

        formatted = self.generator._format_changes(changes)

        assert len(formatted) == 1
        assert formatted[0]["field"] == "company_name"
        assert formatted[0]["change_type"] == "overwritten"
        assert "description" in formatted[0]

    def test_describe_change_overwritten(self):
        """Test description for overwritten changes."""
        change = {
            "field": "company_name",
            "type": "overwritten",
            "old_value": "Old Name",
            "new_value": "New Name"
        }

        desc = self.generator._describe_change(change)

        assert "company_name" in desc
        assert "Old Name" in desc
        assert "New Name" in desc

    def test_describe_change_merged(self):
        """Test description for merged changes."""
        change = {
            "field": "services",
            "type": "merged",
            "added_items": ["service1", "service2"]
        }

        desc = self.generator._describe_change(change)

        assert "services" in desc
        assert "added" in desc.lower()

    def test_describe_change_updated(self):
        """Test description for updated changes."""
        change = {
            "field": "call_settings",
            "type": "updated",
            "changed_keys": ["timeout", "retries"]
        }

        desc = self.generator._describe_change(change)

        assert "call_settings" in desc
        assert "timeout" in desc
        assert "retries" in desc

    def test_extract_resolved_questions(self):
        """Test extracting resolved questions."""
        changes = [
            {
                "field": "questions_or_unknowns",
                "type": "updated",
                "resolved": ["Question 1", "Question 2"]
            },
            {"field": "other", "type": "overwritten"}
        ]

        resolved = self.generator._extract_resolved_questions(changes)

        assert len(resolved) == 2
        assert "Question 1" in resolved

    def test_calculate_statistics(self):
        """Test statistics calculation."""
        changes = [
            {"field": "company_name", "type": "overwritten"},
            {"field": "services", "type": "merged"},
            {"field": "notes", "type": "merged"},
            {"field": "hours", "type": "overwritten"}
        ]

        stats = self.generator._calculate_statistics(changes)

        assert stats["total_changes"] == 4
        assert stats["fields_affected"] == 4
        assert stats["by_type"]["overwritten"] == 2
        assert stats["by_type"]["merged"] == 2

    def test_assess_impact_routing(self):
        """Test impact assessment for routing changes."""
        changes = [
            {"field": "emergency_routing_rules.contacts", "type": "merged"}
        ]

        impact = self.generator._assess_impact(changes)

        assert impact["routing_affected"] == True
        assert len(impact["critical_changes"]) > 0

    def test_assess_impact_hours(self):
        """Test impact assessment for hours changes."""
        changes = [
            {"field": "business_hours", "type": "overwritten"}
        ]

        impact = self.generator._assess_impact(changes)

        assert impact["hours_affected"] == True
        assert "Business hours updated" in impact["critical_changes"]

    def test_assess_impact_prompt(self):
        """Test impact assessment for prompt-affecting changes."""
        changes = [
            {"field": "company_name", "type": "overwritten"},
            {"field": "services_supported", "type": "merged"}
        ]

        impact = self.generator._assess_impact(changes)

        assert impact["agent_prompt_affected"] == True

    def test_assess_impact_minimal(self):
        """Test impact assessment for minor changes."""
        changes = [
            {"field": "notes", "type": "appended"}
        ]

        impact = self.generator._assess_impact(changes)

        assert impact["routing_affected"] == False
        assert impact["hours_affected"] == False


class TestGenerateChangelog:
    """Test cases for the convenience function."""

    def test_generate_changelog_function(self, sample_v1_memo):
        """Test the convenience function."""
        v2_memo = {**sample_v1_memo, "version": "v2"}
        changes = []

        changelog = generate_changelog(sample_v1_memo, v2_memo, changes)

        assert "version_info" in changelog
        assert changelog["version_info"]["account_id"] == sample_v1_memo["account_id"]

    def test_generate_changelog_with_source_files(self, sample_v1_memo):
        """Test changelog with source files."""
        v2_memo = {**sample_v1_memo, "version": "v2"}
        changes = []
        source_files = {"v1": "demo.txt", "v2": "onboarding.txt"}

        changelog = generate_changelog(
            sample_v1_memo, v2_memo, changes,
            source_files=source_files
        )

        assert changelog["source_files"]["v1"] == "demo.txt"
        assert changelog["source_files"]["v2"] == "onboarding.txt"


class TestCompareMemos:
    """Test cases for the compare_memos function."""

    def test_compare_identical_memos(self):
        """Test comparing identical memos."""
        memo = {
            "account_id": "test",
            "company_name": "Test",
            "version": "v1"
        }

        changes = compare_memos(memo, memo)

        # Only version should differ if we allow it
        changes_without_version = [c for c in changes if c["field"] != "version"]
        assert len(changes_without_version) == 0

    def test_compare_different_values(self):
        """Test comparing memos with different values."""
        v1 = {"account_id": "test", "company_name": "Old"}
        v2 = {"account_id": "test", "company_name": "New"}

        changes = compare_memos(v1, v2)

        change = next((c for c in changes if c["field"] == "company_name"), None)
        assert change is not None
        assert change["type"] == "modified"

    def test_compare_added_field(self):
        """Test comparing memos with added field."""
        v1 = {"account_id": "test"}
        v2 = {"account_id": "test", "new_field": "value"}

        changes = compare_memos(v1, v2)

        change = next((c for c in changes if c["field"] == "new_field"), None)
        assert change is not None
        assert change["type"] == "added"

    def test_compare_removed_field(self):
        """Test comparing memos with removed field."""
        v1 = {"account_id": "test", "old_field": "value"}
        v2 = {"account_id": "test"}

        changes = compare_memos(v1, v2)

        change = next((c for c in changes if c["field"] == "old_field"), None)
        assert change is not None
        assert change["type"] == "removed"

    def test_compare_list_changes(self):
        """Test comparing memos with list changes."""
        v1 = {"services": ["a", "b"]}
        v2 = {"services": ["a", "b", "c"]}

        changes = compare_memos(v1, v2)

        change = next((c for c in changes if c["field"] == "services"), None)
        assert change is not None
        assert change["type"] == "merged"
        assert "c" in change.get("added_items", [])

    def test_compare_dict_changes(self):
        """Test comparing memos with dict changes."""
        v1 = {"config": {"timeout": 30, "retries": 2}}
        v2 = {"config": {"timeout": 60, "retries": 2}}

        changes = compare_memos(v1, v2)

        change = next((c for c in changes if c["field"] == "config"), None)
        assert change is not None
        assert change["type"] == "updated"
        assert "timeout" in change.get("changed_keys", [])

    def test_compare_skips_metadata(self):
        """Test that metadata fields are skipped."""
        v1 = {
            "account_id": "test",
            "_metadata": {"saved_at": "time1"},
            "created_at": "time1"
        }
        v2 = {
            "account_id": "test",
            "_metadata": {"saved_at": "time2"},
            "created_at": "time2"
        }

        changes = compare_memos(v1, v2)

        # Should not include metadata changes
        assert len(changes) == 0


class TestSummarizeFunction:
    """Test cases for the _summarize helper function."""

    def test_summarize_none(self):
        """Test summarizing None."""
        assert _summarize(None) == "None"

    def test_summarize_list(self):
        """Test summarizing list."""
        result = _summarize([1, 2, 3])
        assert "3 items" in result

    def test_summarize_dict(self):
        """Test summarizing dict."""
        result = _summarize({"key": "value"})
        assert "key" in result

    def test_summarize_long_string(self):
        """Test summarizing long string."""
        long_string = "x" * 100
        result = _summarize(long_string)
        assert "..." in result
        assert len(result) < len(long_string)

    def test_summarize_short_string(self):
        """Test summarizing short string."""
        short = "hello"
        result = _summarize(short)
        assert result == short
