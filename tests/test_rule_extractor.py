"""
Tests for the rule-based extractor.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.extractor.rule_extractor import RuleBasedExtractor, ExtractionResult


class TestRuleBasedExtractor:
    """Test cases for RuleBasedExtractor."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize extractor for each test."""
        self.extractor = RuleBasedExtractor()

    def test_extract_phone_numbers(self, sample_demo_transcript):
        """Test phone number extraction."""
        results = self.extractor.extract_phone_numbers(sample_demo_transcript)

        assert len(results) >= 2
        phones = [r.value for r in results]
        # Check that we found the expected phone numbers
        assert any("555" in p and "123" in p and "4567" in p for p in phones)
        assert any("555" in p and "987" in p and "6543" in p for p in phones)

    def test_extract_phone_various_formats(self):
        """Test phone extraction with various formats."""
        text = """
        Call us at (555) 123-4567 or 555.987.6543.
        International: +1-555-111-2222
        Plain: 5553334444
        """
        results = self.extractor.extract_phone_numbers(text)

        assert len(results) >= 3
        # All should be normalized
        for r in results:
            assert r.confidence > 0.8

    def test_extract_emails(self, sample_demo_transcript):
        """Test email extraction."""
        results = self.extractor.extract_emails(sample_demo_transcript)

        assert len(results) >= 1
        emails = [r.value for r in results]
        assert "info@abcfire.com" in emails

    def test_extract_emails_various_formats(self):
        """Test email extraction with various formats."""
        text = """
        Contact: john.smith@company.com
        Support: support@abc-corp.org
        Sales: sales123@test.co.uk
        """
        results = self.extractor.extract_emails(text)

        assert len(results) == 3
        emails = [r.value for r in results]
        assert "john.smith@company.com" in emails
        assert "support@abc-corp.org" in emails

    def test_extract_business_hours(self, sample_demo_transcript):
        """Test business hours extraction."""
        result = self.extractor.extract_business_hours(sample_demo_transcript)

        assert result is not None
        assert result.value["start"] is not None
        assert result.value["end"] is not None
        # Should have days
        if result.value.get("days"):
            assert "Monday" in result.value["days"] or "Friday" in result.value["days"]

    def test_extract_business_hours_various_formats(self):
        """Test business hours with various formats."""
        test_cases = [
            ("Open 9am to 5pm", "9", "5"),
            ("Hours: 8:00 AM - 6:00 PM", "8", "6"),
            ("Business hours 7 AM until 4 PM", "7", "4"),
        ]

        for text, expected_start, expected_end in test_cases:
            result = self.extractor.extract_business_hours(text)
            if result:
                assert expected_start in result.value.get("start", "")

    def test_extract_timezone(self, sample_demo_transcript):
        """Test timezone extraction."""
        result = self.extractor.extract_timezone(sample_demo_transcript)

        assert result is not None
        assert result.value == "America/New_York"

    def test_extract_timezone_various_formats(self):
        """Test timezone extraction with various formats."""
        test_cases = [
            ("Eastern Time", "America/New_York"),
            ("PST", "America/Los_Angeles"),
            ("Central Standard Time", "America/Chicago"),
            ("MT", "America/Denver"),
        ]

        for text, expected_tz in test_cases:
            result = self.extractor.extract_timezone(text)
            assert result is not None, f"Failed to extract timezone from: {text}"
            assert result.value == expected_tz

    def test_extract_services(self, sample_demo_transcript):
        """Test service extraction."""
        results = self.extractor.extract_services(sample_demo_transcript)

        assert len(results) >= 1
        services = [r.value for r in results]
        assert "fire protection" in services

    def test_extract_services_all_types(self):
        """Test extraction of all service types."""
        text = """
        We provide fire sprinkler installation, electrical wiring,
        HVAC repair, plumbing services, security cameras, and
        general facility maintenance.
        """
        results = self.extractor.extract_services(text)

        services = [r.value for r in results]
        assert "fire protection" in services
        assert "electrical" in services
        assert "hvac" in services
        assert "plumbing" in services
        assert "security" in services
        assert "facility maintenance" in services

    def test_extract_emergency_indicators(self, sample_demo_transcript):
        """Test emergency keyword extraction."""
        results = self.extractor.extract_emergency_indicators(sample_demo_transcript)

        assert len(results) >= 1
        keywords = [r.value for r in results]
        assert any("emergency" in k or "fire" in k or "sprinkler" in k for k in keywords)

    def test_extract_contact_names(self, sample_demo_transcript):
        """Test contact name extraction."""
        results = self.extractor.extract_contact_names(sample_demo_transcript)

        names = [r.value for r in results]
        assert any("John" in n or "Smith" in n for n in names)

    def test_extract_address(self, sample_demo_transcript):
        """Test address extraction."""
        result = self.extractor.extract_address(sample_demo_transcript)

        assert result is not None
        assert "123" in result.value
        assert "Main" in result.value
        assert "Springfield" in result.value

    def test_extract_all(self, sample_demo_transcript):
        """Test full extraction."""
        results = self.extractor.extract_all(sample_demo_transcript)

        # Should have all expected keys
        expected_keys = [
            "company_name", "business_hours", "phone_numbers",
            "emails", "address", "timezone", "services",
            "emergency_keywords", "contacts"
        ]
        for key in expected_keys:
            assert key in results

        # Phone numbers and services should be lists
        assert isinstance(results["phone_numbers"], list)
        assert isinstance(results["services"], list)

    def test_empty_transcript(self, empty_transcript):
        """Test extraction from empty transcript."""
        results = self.extractor.extract_all(empty_transcript)

        # Should return structure without errors
        assert isinstance(results, dict)
        assert results["phone_numbers"] == []

    def test_minimal_transcript(self, minimal_transcript):
        """Test extraction from minimal transcript."""
        results = self.extractor.extract_all(minimal_transcript)

        # Should extract the phone number
        assert len(results["phone_numbers"]) >= 1
        phones = [r.value for r in results["phone_numbers"]]
        assert any("555" in p and "111" in p and "2222" in p for p in phones)

    def test_normalize_time(self):
        """Test time normalization."""
        assert self.extractor._normalize_time("8am") == "8:00 AM"
        assert self.extractor._normalize_time("5 PM") == "5:00 PM"
        assert self.extractor._normalize_time("12:30pm") == "12:30PM"

    def test_normalize_days(self):
        """Test day normalization."""
        result = self.extractor._normalize_days(["mon", "tue"])
        assert "Monday" in result
        assert "Tuesday" in result

        result = self.extractor._normalize_days(["weekdays"])
        assert len(result) == 5

        result = self.extractor._normalize_days(["monday through friday"])
        assert len(result) == 5

    def test_format_phone(self):
        """Test phone number formatting."""
        assert self.extractor._format_phone("5551234567") == "(555) 123-4567"
        assert self.extractor._format_phone("15551234567") == "+1 (555) 123-4567"

    def test_extraction_confidence_scores(self, sample_demo_transcript):
        """Test that extractions have confidence scores."""
        results = self.extractor.extract_all(sample_demo_transcript)

        # Phone numbers should have high confidence
        for phone in results["phone_numbers"]:
            assert phone.confidence >= 0.8

        # Emails should have high confidence
        for email in results["emails"]:
            assert email.confidence >= 0.9

    def test_no_duplicate_phones(self):
        """Test that duplicate phone numbers are removed."""
        text = """
        Call (555) 123-4567 for sales.
        Emergency line: 555-123-4567
        After hours: 5551234567
        """
        results = self.extractor.extract_phone_numbers(text)

        # Should only have one unique phone
        assert len(results) == 1

    def test_no_duplicate_emails(self):
        """Test that duplicate emails are removed."""
        text = """
        Contact info@company.com or INFO@COMPANY.COM for help.
        """
        results = self.extractor.extract_emails(text)

        # Should only have one unique email (case-insensitive)
        assert len(results) == 1
