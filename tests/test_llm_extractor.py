"""
Tests for the LLM-based and hybrid extractors.
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.extractor.llm_extractor import (
    LLMExtractor,
    LLMConfig,
    HybridExtractor,
    create_extractor
)


class TestLLMConfig:
    """Test cases for LLMConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = LLMConfig()

        assert config.model == "llama3:8b"
        assert config.base_url == "http://localhost:11434"
        assert config.timeout == 120.0
        assert config.temperature == 0.1
        assert config.max_tokens == 4096

    def test_custom_config(self):
        """Test custom configuration values."""
        config = LLMConfig(
            model="llama3:70b",
            base_url="http://custom:8000",
            timeout=60.0,
            temperature=0.5,
            max_tokens=2048
        )

        assert config.model == "llama3:70b"
        assert config.base_url == "http://custom:8000"
        assert config.timeout == 60.0
        assert config.temperature == 0.5
        assert config.max_tokens == 2048


class TestLLMExtractor:
    """Test cases for LLMExtractor."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize extractor for each test."""
        self.extractor = LLMExtractor()

    def test_is_available_when_ollama_down(self):
        """Test availability check when Ollama is not running."""
        # By default, Ollama is likely not running in test environment
        # This should return False without throwing an error
        with patch('httpx.get', side_effect=Exception("Connection refused")):
            extractor = LLMExtractor()
            assert extractor.is_available == False

    @patch('httpx.get')
    def test_is_available_when_model_exists(self, mock_get):
        """Test availability when Ollama has the model."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [{"name": "llama3:8b"}, {"name": "other:model"}]
        }
        mock_get.return_value = mock_response

        extractor = LLMExtractor()
        # Force re-check
        extractor._available = None
        assert extractor.is_available == True

    @patch('httpx.get')
    def test_is_available_when_model_missing(self, mock_get):
        """Test availability when model is not loaded."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [{"name": "other:model"}]
        }
        mock_get.return_value = mock_response

        extractor = LLMExtractor()
        extractor._available = None
        assert extractor.is_available == False

    def test_parse_json_response_direct(self):
        """Test parsing direct JSON response."""
        response = '{"company_name": "Test Company", "services_supported": ["fire"]}'
        result = self.extractor._parse_json_response(response)

        assert result["company_name"] == "Test Company"
        assert "fire" in result["services_supported"]

    def test_parse_json_response_markdown(self):
        """Test parsing JSON from markdown code block."""
        response = '''Here is the extracted data:
        ```json
        {"company_name": "Test Company"}
        ```
        '''
        result = self.extractor._parse_json_response(response)

        assert result["company_name"] == "Test Company"

    def test_parse_json_response_embedded(self):
        """Test parsing embedded JSON."""
        response = 'The extracted data is: {"company_name": "Test"} from the transcript.'
        result = self.extractor._parse_json_response(response)

        assert result["company_name"] == "Test"

    def test_parse_json_response_invalid(self):
        """Test parsing invalid JSON returns empty dict."""
        response = "This is not valid JSON at all"
        result = self.extractor._parse_json_response(response)

        assert result == {}

    def test_extract_raises_when_unavailable(self, sample_demo_transcript):
        """Test that extract raises when Ollama unavailable."""
        with patch.object(self.extractor, 'is_available', False):
            with pytest.raises(RuntimeError, match="Ollama is not available"):
                self.extractor.extract(sample_demo_transcript)

    @patch('httpx.post')
    def test_extract_success(self, mock_post, sample_demo_transcript):
        """Test successful extraction with mocked Ollama."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": '{"company_name": "ABC Fire", "services_supported": ["fire protection"]}'
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        with patch.object(self.extractor, 'is_available', True):
            result = self.extractor.extract(sample_demo_transcript)

        assert result["company_name"] == "ABC Fire"
        assert "fire protection" in result["services_supported"]


class TestHybridExtractor:
    """Test cases for HybridExtractor."""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Initialize extractor for each test."""
        self.extractor = HybridExtractor()

    def test_extract_with_llm_disabled(self, sample_demo_transcript):
        """Test extraction with LLM disabled falls back to rules."""
        result = self.extractor.extract(sample_demo_transcript, use_llm=False)

        assert result["extraction_method"] == "rule"
        assert "data" in result
        assert "rule_validation" in result

    def test_extract_without_llm_available(self, sample_demo_transcript):
        """Test extraction when LLM is not available."""
        with patch.object(self.extractor.llm_extractor, 'is_available', False):
            result = self.extractor.extract(sample_demo_transcript, use_llm=True)

        assert result["extraction_method"] == "rule"
        assert result["llm_available"] == False

    @patch.object(LLMExtractor, 'extract')
    def test_extract_with_llm_success(self, mock_llm_extract, sample_demo_transcript):
        """Test extraction when LLM succeeds."""
        mock_llm_extract.return_value = {
            "company_name": "ABC Fire Protection",
            "services_supported": ["fire protection"],
            "emergency_contacts": []
        }

        with patch.object(self.extractor.llm_extractor, 'is_available', True):
            result = self.extractor.extract(sample_demo_transcript, use_llm=True)

        assert result["extraction_method"] == "llm"
        assert result["data"]["company_name"] == "ABC Fire Protection"

    @patch.object(LLMExtractor, 'extract')
    def test_extract_llm_failure_fallback(self, mock_llm_extract, sample_demo_transcript):
        """Test extraction falls back to rules when LLM fails."""
        mock_llm_extract.side_effect = Exception("LLM error")

        with patch.object(self.extractor.llm_extractor, 'is_available', True):
            result = self.extractor.extract(sample_demo_transcript, use_llm=True)

        assert result["extraction_method"] == "rule"

    def test_rule_validation_always_runs(self, sample_demo_transcript):
        """Test that rule validation runs regardless of LLM status."""
        result = self.extractor.extract(sample_demo_transcript, use_llm=False)

        assert "rule_validation" in result
        assert isinstance(result["rule_validation"], dict)

    def test_confidence_scores_calculated(self, sample_demo_transcript):
        """Test that confidence scores are calculated."""
        result = self.extractor.extract(sample_demo_transcript, use_llm=False)

        assert "confidence_scores" in result
        # Should have some confidence scores
        assert len(result["confidence_scores"]) > 0

    def test_convert_rule_to_data(self, sample_demo_transcript):
        """Test rule-to-data conversion."""
        rule_data = self.extractor.rule_extractor.extract_all(sample_demo_transcript)
        converted = self.extractor._convert_rule_to_data(rule_data)

        # Should have expected structure
        assert "company_name" in converted
        assert "services_supported" in converted
        assert isinstance(converted["services_supported"], list)
        assert "emergency_contacts" in converted

    def test_merge_and_validate_adds_timezone(self, sample_demo_transcript):
        """Test that merge adds timezone from rules."""
        llm_data = {
            "business_hours": {
                "days": ["Monday", "Friday"],
                "start": "8 AM",
                "end": "5 PM"
            }
        }
        rule_data = self.extractor.rule_extractor.extract_all(sample_demo_transcript)
        current = {"business_hours": llm_data["business_hours"]}

        merged = self.extractor._merge_and_validate(llm_data, rule_data, current)

        # Should have timezone added from rule extraction
        assert merged["business_hours"].get("timezone") == "America/New_York"


class TestCreateExtractor:
    """Test cases for the factory function."""

    def test_create_extractor_default(self):
        """Test creating extractor with defaults."""
        extractor = create_extractor()

        assert isinstance(extractor, HybridExtractor)

    def test_create_extractor_with_config(self):
        """Test creating extractor with custom config."""
        config = LLMConfig(model="custom:model")
        extractor = create_extractor(llm_enabled=True, llm_config=config)

        assert isinstance(extractor, HybridExtractor)
        assert extractor.llm_extractor.config.model == "custom:model"

    def test_create_extractor_disabled_llm(self):
        """Test creating extractor with LLM disabled."""
        extractor = create_extractor(llm_enabled=False)

        assert isinstance(extractor, HybridExtractor)
