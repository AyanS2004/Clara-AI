"""
Tests for the memo merger.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.diff.merger import MemoMerger, merge_memos


class TestMemoMerger:
    """Test cases for MemoMerger."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize merger for each test."""
        self.merger = MemoMerger()

    def test_merge_returns_v2_memo_and_changes(self, sample_v1_memo, sample_onboarding_data):
        """Test that merge returns both v2 memo and changes list."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        assert isinstance(v2_memo, dict)
        assert isinstance(changes, list)
        assert v2_memo["version"] == "v2"

    def test_overwrite_company_name(self, sample_v1_memo, sample_onboarding_data):
        """Test company name is overwritten."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        assert v2_memo["company_name"] == "ABC Fire Protection Services, LLC"

        # Should have a change record
        change = next((c for c in changes if c["field"] == "company_name"), None)
        assert change is not None
        assert change["type"] == "overwritten"

    def test_overwrite_business_hours(self, sample_v1_memo, sample_onboarding_data):
        """Test business hours are overwritten."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        bh = v2_memo["business_hours"]
        assert len(bh["days"]) == 5
        assert bh["timezone"] == "America/New_York"

    def test_merge_services_union(self, sample_v1_memo, sample_onboarding_data):
        """Test services are merged (union)."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        services = v2_memo["services_supported"]
        # Should have both old and new services
        assert "fire protection" in services
        assert "facility maintenance" in services

    def test_merge_emergency_definition(self, sample_v1_memo, sample_onboarding_data):
        """Test emergency definitions are merged."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        emergencies = v2_memo["emergency_definition"]
        # Should include both old and new
        assert "fire alarm" in emergencies or "fire alarm going off" in emergencies

    def test_merge_emergency_contacts(self, sample_v1_memo, sample_onboarding_data):
        """Test emergency contacts are merged correctly."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        contacts = v2_memo["emergency_routing_rules"]["contacts"]
        # Should have both contacts
        assert len(contacts) >= 2

        # John Smith should be updated (matched by phone)
        john = next((c for c in contacts if "John" in str(c.get("name", ""))), None)
        assert john is not None

        # Sarah should be added
        sarah = next((c for c in contacts if "Sarah" in str(c.get("name", ""))), None)
        assert sarah is not None

    def test_preserve_call_transfer_rules(self, sample_v1_memo, sample_onboarding_data):
        """Test call transfer rules are preserved unless explicitly updated."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        # Should preserve original values if not in onboarding
        assert v2_memo["call_transfer_rules"]["timeout_seconds"] == 30
        assert v2_memo["call_transfer_rules"]["retries"] == 2

    def test_questions_resolved(self, sample_v1_memo, sample_onboarding_data):
        """Test that questions are resolved when data is provided."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        questions = v2_memo["questions_or_unknowns"]
        # Timezone question should be resolved
        assert not any("timezone" in q.lower() for q in questions)

    def test_notes_appended(self, sample_v1_memo, sample_onboarding_data):
        """Test notes are appended."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        notes = v2_memo.get("notes", "")
        # Should include onboarding notes
        assert "callback" in notes.lower() or "30 minute" in notes.lower()

    def test_version_info_updated(self, sample_v1_memo, sample_onboarding_data):
        """Test version info is updated correctly."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        assert v2_memo["version"] == "v2"
        assert v2_memo.get("previous_version") == "v1"
        assert "updated_at" in v2_memo

    def test_account_id_preserved(self, sample_v1_memo, sample_onboarding_data):
        """Test account_id is preserved."""
        v2_memo, changes = self.merger.merge(sample_v1_memo, sample_onboarding_data)

        assert v2_memo["account_id"] == sample_v1_memo["account_id"]

    def test_no_changes_when_identical(self, sample_v1_memo):
        """Test no changes recorded when data is identical."""
        # Onboarding with same data
        onboarding = {
            "data": {
                "company_name": sample_v1_memo["company_name"]
            }
        }

        v2_memo, changes = self.merger.merge(sample_v1_memo, onboarding)

        # Should have minimal changes
        company_changes = [c for c in changes if c["field"] == "company_name"]
        assert len(company_changes) == 0

    def test_empty_onboarding_data(self, sample_v1_memo):
        """Test merge with empty onboarding data."""
        onboarding = {"data": {}}

        v2_memo, changes = self.merger.merge(sample_v1_memo, onboarding)

        # Should return updated v2 with minimal changes
        assert v2_memo["version"] == "v2"
        assert v2_memo["company_name"] == sample_v1_memo["company_name"]

    def test_normalize_phone(self):
        """Test phone normalization."""
        assert self.merger._normalize_phone("(555) 123-4567") == "5551234567"
        assert self.merger._normalize_phone("555-123-4567") == "5551234567"
        assert self.merger._normalize_phone("+1 555 123 4567") == "15551234567"

    def test_values_differ(self):
        """Test value comparison."""
        assert self.merger._values_differ(None, "value") == True
        assert self.merger._values_differ("value", None) == True
        assert self.merger._values_differ(None, None) == False
        assert self.merger._values_differ("same", "same") == False
        assert self.merger._values_differ("old", "new") == True
        assert self.merger._values_differ({"a": 1}, {"a": 2}) == True

    def test_summarize_value(self):
        """Test value summarization."""
        assert self.merger._summarize_value(None) == "None"
        assert "[3 items]" in self.merger._summarize_value([1, 2, 3])
        # Long dict should be truncated
        long_dict = {"key": "x" * 200}
        summary = self.merger._summarize_value(long_dict)
        assert "..." in summary


class TestMergeMemos:
    """Test cases for the merge_memos convenience function."""

    def test_merge_memos_function(self, sample_v1_memo, sample_onboarding_data):
        """Test the convenience function."""
        v2_memo, changes = merge_memos(sample_v1_memo, sample_onboarding_data)

        assert v2_memo["version"] == "v2"
        assert isinstance(changes, list)


class TestMergeEdgeCases:
    """Edge case tests for merger."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize merger for each test."""
        self.merger = MemoMerger()

    def test_merge_with_missing_fields_in_v1(self, sample_onboarding_data):
        """Test merge when v1 has missing fields."""
        minimal_v1 = {
            "account_id": "test",
            "company_name": "Test",
            "version": "v1"
        }

        v2_memo, changes = self.merger.merge(minimal_v1, sample_onboarding_data)

        # Should add new data without errors
        assert v2_memo["version"] == "v2"
        assert v2_memo["company_name"] == "ABC Fire Protection Services, LLC"

    def test_merge_with_nested_data_updates(self):
        """Test merge with complex nested updates."""
        v1 = {
            "account_id": "test",
            "company_name": "Test",
            "emergency_routing_rules": {
                "contacts": [
                    {"name": "John", "phone": "555-1111", "order": 1}
                ],
                "order": ["Contact 1: John"],
                "fallback": "Leave message"
            },
            "questions_or_unknowns": ["Timezone unknown"],
            "version": "v1"
        }

        onboarding = {
            "data": {
                "business_hours": {"timezone": "America/New_York"},
                "emergency_contacts": [
                    {"name": "John Smith", "phone": "555-1111", "email": "john@test.com", "order": 1}
                ]
            }
        }

        v2_memo, changes = self.merger.merge(v1, onboarding)

        # John should have email added
        john = v2_memo["emergency_routing_rules"]["contacts"][0]
        assert john["name"] == "John Smith"

        # Timezone question should be resolved
        assert not any("timezone" in q.lower() for q in v2_memo["questions_or_unknowns"])

    def test_merge_contact_update_preserves_order(self):
        """Test that contact order is preserved during updates."""
        v1 = {
            "account_id": "test",
            "company_name": "Test",
            "emergency_routing_rules": {
                "contacts": [
                    {"name": "First", "phone": "555-1111", "order": 1},
                    {"name": "Second", "phone": "555-2222", "order": 2}
                ],
                "order": [],
                "fallback": ""
            },
            "version": "v1"
        }

        onboarding = {
            "data": {
                "emergency_contacts": [
                    {"name": "First Updated", "phone": "555-1111", "order": 1}
                ]
            }
        }

        v2_memo, changes = self.merger.merge(v1, onboarding)

        contacts = v2_memo["emergency_routing_rules"]["contacts"]
        # Should still have both contacts
        assert len(contacts) == 2
        # First should be updated
        first = next(c for c in contacts if "1111" in c.get("phone", ""))
        assert first["name"] == "First Updated"
