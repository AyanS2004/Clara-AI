"""
LLM-based extractor using Ollama for transcript field extraction.
Primary extraction method with rule-based fallback.
"""

import json
import logging
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

try:
    import httpx
except ImportError:
    httpx = None

try:
    import ollama
except ImportError:
    ollama = None

from .rule_extractor import RuleBasedExtractor, ExtractionResult

logger = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    """Configuration for LLM extraction."""
    model: str = "llama3:8b"
    base_url: str = "http://localhost:11434"
    timeout: float = 120.0
    temperature: float = 0.1
    max_tokens: int = 4096


class LLMExtractor:
    """
    Extracts structured data from transcripts using a local LLM via Ollama.
    """

    EXTRACTION_PROMPT = """You are a data extraction assistant. Analyze the following transcript from a business call and extract structured information.

IMPORTANT RULES:
1. Only extract information that is EXPLICITLY stated in the transcript
2. Do NOT make assumptions or invent data
3. If information is not clearly stated, use null
4. For uncertain information, add it to "questions_or_unknowns"

Extract the following fields and return ONLY valid JSON:

{
  "company_name": "string or null",
  "business_hours": {
    "days": ["Monday", "Tuesday", etc.] or null,
    "start": "HH:MM AM/PM" or null,
    "end": "HH:MM AM/PM" or null,
    "timezone": "America/New_York" etc. or null
  },
  "office_address": "string or null",
  "services_supported": ["service1", "service2"] or [],
  "emergency_definition": ["what counts as emergency"] or [],
  "emergency_contacts": [
    {
      "name": "string",
      "phone": "string",
      "role": "string or null",
      "order": 1
    }
  ] or [],
  "non_emergency_contacts": [] or [],
  "after_hours_handling": "description or null",
  "special_instructions": "string or null",
  "questions_or_unknowns": ["list of unclear items"]
}

TRANSCRIPT:
---
{transcript}
---

Return ONLY the JSON object, no explanations or markdown."""

    def __init__(self, config: Optional[LLMConfig] = None):
        """Initialize the LLM extractor."""
        self.config = config or LLMConfig()
        self._client = None
        self._available = None

    @property
    def is_available(self) -> bool:
        """Check if Ollama is available and the model is loaded."""
        if self._available is not None:
            return self._available

        self._available = False
        try:
            if httpx:
                response = httpx.get(
                    f"{self.config.base_url}/api/tags",
                    timeout=5.0
                )
                if response.status_code == 200:
                    data = response.json()
                    models = [m.get("name", "") for m in data.get("models", [])]
                    self._available = any(self.config.model in m for m in models)
                    if not self._available:
                        logger.warning(f"Model {self.config.model} not found. Available: {models}")
        except Exception as e:
            logger.warning(f"Ollama not available: {e}")

        return self._available

    def extract(self, transcript: str) -> Dict[str, Any]:
        """
        Extract structured data from a transcript using the LLM.

        Args:
            transcript: The raw transcript text

        Returns:
            Dictionary of extracted fields
        """
        if not self.is_available:
            raise RuntimeError("Ollama is not available or model not loaded")

        prompt = self.EXTRACTION_PROMPT.format(transcript=transcript)

        try:
            response = httpx.post(
                f"{self.config.base_url}/api/generate",
                json={
                    "model": self.config.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": self.config.temperature,
                        "num_predict": self.config.max_tokens,
                    }
                },
                timeout=self.config.timeout
            )
            response.raise_for_status()

            result = response.json()
            response_text = result.get("response", "")

            # Parse JSON from response
            extracted = self._parse_json_response(response_text)
            return extracted

        except httpx.TimeoutException:
            logger.error("LLM request timed out")
            raise
        except Exception as e:
            logger.error(f"LLM extraction failed: {e}")
            raise

    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON from LLM response, handling common issues."""
        # Try direct parse first
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from markdown code blocks
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Try to find JSON object in response
        brace_match = re.search(r"\{[\s\S]*\}", response)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass

        # Return empty dict if parsing fails
        logger.warning("Could not parse JSON from LLM response")
        return {}


class HybridExtractor:
    """
    Combines LLM and rule-based extraction for robust data extraction.
    Uses LLM as primary method with rule-based validation and fallback.
    """

    def __init__(self, llm_config: Optional[LLMConfig] = None):
        """Initialize the hybrid extractor."""
        self.llm_extractor = LLMExtractor(llm_config)
        self.rule_extractor = RuleBasedExtractor()

    def extract(self, transcript: str, use_llm: bool = True) -> Dict[str, Any]:
        """
        Extract data using hybrid approach.

        Args:
            transcript: The raw transcript text
            use_llm: Whether to attempt LLM extraction first

        Returns:
            Dictionary of extracted fields with metadata
        """
        result = {
            "extraction_method": "none",
            "llm_available": self.llm_extractor.is_available,
            "data": {},
            "rule_validation": {},
            "confidence_scores": {},
        }

        llm_data = {}
        rule_data = {}

        # Try LLM extraction if enabled and available
        if use_llm and self.llm_extractor.is_available:
            try:
                llm_data = self.llm_extractor.extract(transcript)
                result["extraction_method"] = "llm"
                result["data"] = llm_data
                logger.info("LLM extraction successful")
            except Exception as e:
                logger.warning(f"LLM extraction failed, falling back to rules: {e}")

        # Always run rule-based extraction for validation
        rule_data = self.rule_extractor.extract_all(transcript)
        result["rule_validation"] = self._format_rule_results(rule_data)

        # If LLM failed or unavailable, use rule-based as primary
        if not llm_data:
            result["extraction_method"] = "rule"
            result["data"] = self._convert_rule_to_data(rule_data)
            logger.info("Using rule-based extraction")

        # Merge and validate
        result["data"] = self._merge_and_validate(
            llm_data or {},
            rule_data,
            result["data"]
        )

        # Calculate confidence scores
        result["confidence_scores"] = self._calculate_confidence(result["data"], rule_data)

        return result

    def _format_rule_results(self, rule_data: Dict) -> Dict:
        """Format rule extraction results for output."""
        formatted = {}
        for key, value in rule_data.items():
            if isinstance(value, ExtractionResult):
                formatted[key] = {
                    "value": value.value,
                    "confidence": value.confidence,
                    "source": value.source[:100] if value.source else None
                }
            elif isinstance(value, list) and value and isinstance(value[0], ExtractionResult):
                formatted[key] = [
                    {
                        "value": v.value,
                        "confidence": v.confidence,
                        "source": v.source[:100] if v.source else None
                    }
                    for v in value
                ]
        return formatted

    def _convert_rule_to_data(self, rule_data: Dict) -> Dict[str, Any]:
        """Convert rule extraction results to data format."""
        data = {
            "company_name": None,
            "business_hours": None,
            "office_address": None,
            "services_supported": [],
            "emergency_definition": [],
            "emergency_contacts": [],
            "non_emergency_contacts": [],
            "after_hours_handling": None,
            "special_instructions": None,
            "questions_or_unknowns": [],
        }

        # Map rule results to data fields
        if rule_data.get("company_name"):
            data["company_name"] = rule_data["company_name"].value

        if rule_data.get("business_hours"):
            bh = rule_data["business_hours"].value
            data["business_hours"] = {
                "days": bh.get("days", []),
                "start": bh.get("start"),
                "end": bh.get("end"),
                "timezone": None
            }

        if rule_data.get("timezone"):
            if data["business_hours"]:
                data["business_hours"]["timezone"] = rule_data["timezone"].value
            else:
                data["business_hours"] = {"timezone": rule_data["timezone"].value}

        if rule_data.get("address"):
            data["office_address"] = rule_data["address"].value

        if rule_data.get("services"):
            data["services_supported"] = [s.value for s in rule_data["services"]]

        if rule_data.get("emergency_keywords"):
            data["emergency_definition"] = [e.value for e in rule_data["emergency_keywords"]]

        # Build contacts from phone numbers and names
        phones = rule_data.get("phone_numbers", [])
        names = rule_data.get("contacts", [])

        for i, phone in enumerate(phones[:3]):  # Limit to 3 contacts
            contact = {
                "name": names[i].value if i < len(names) else None,
                "phone": phone.value,
                "role": None,
                "order": i + 1
            }
            data["emergency_contacts"].append(contact)

        return data

    def _merge_and_validate(self, llm_data: Dict, rule_data: Dict, current: Dict) -> Dict:
        """Merge LLM and rule data, preferring LLM but validating with rules."""
        merged = current.copy()

        # Use rule-based phone numbers to validate/supplement LLM contacts
        rule_phones = [p.value for p in rule_data.get("phone_numbers", [])]

        if merged.get("emergency_contacts"):
            for contact in merged["emergency_contacts"]:
                if contact.get("phone"):
                    # Normalize and check if phone exists in rules
                    normalized = re.sub(r"[^\d]", "", contact["phone"])
                    contact["validated"] = any(
                        normalized in re.sub(r"[^\d]", "", rp)
                        for rp in rule_phones
                    )

        # Add rule-found phones not in LLM data
        llm_phones = set()
        for contact in merged.get("emergency_contacts", []):
            if contact.get("phone"):
                llm_phones.add(re.sub(r"[^\d]", "", contact["phone"]))

        for phone_result in rule_data.get("phone_numbers", []):
            normalized = re.sub(r"[^\d]", "", phone_result.value)
            if normalized not in llm_phones:
                merged.setdefault("additional_phones_found", []).append(phone_result.value)

        # Validate timezone
        if rule_data.get("timezone") and merged.get("business_hours"):
            if not merged["business_hours"].get("timezone"):
                merged["business_hours"]["timezone"] = rule_data["timezone"].value

        return merged

    def _calculate_confidence(self, data: Dict, rule_data: Dict) -> Dict[str, float]:
        """Calculate confidence scores for extracted fields."""
        scores = {}

        # Company name confidence
        if data.get("company_name"):
            scores["company_name"] = 0.8 if rule_data.get("company_name") else 0.6

        # Business hours confidence
        if data.get("business_hours"):
            bh = data["business_hours"]
            if bh.get("start") and bh.get("end") and bh.get("days"):
                scores["business_hours"] = 0.9
            elif bh.get("start") or bh.get("end"):
                scores["business_hours"] = 0.6
            else:
                scores["business_hours"] = 0.3

        # Services confidence
        if data.get("services_supported"):
            scores["services_supported"] = 0.85

        # Contacts confidence
        if data.get("emergency_contacts"):
            validated_count = sum(1 for c in data["emergency_contacts"] if c.get("validated", False))
            total = len(data["emergency_contacts"])
            scores["emergency_contacts"] = validated_count / total if total > 0 else 0.5

        return scores


def create_extractor(llm_enabled: bool = True, llm_config: Optional[LLMConfig] = None) -> HybridExtractor:
    """
    Factory function to create an appropriate extractor.

    Args:
        llm_enabled: Whether to enable LLM extraction
        llm_config: Optional LLM configuration

    Returns:
        Configured HybridExtractor instance
    """
    return HybridExtractor(llm_config)


if __name__ == "__main__":
    # Test the extractors
    logging.basicConfig(level=logging.INFO)

    sample_transcript = """
    Welcome to ABC Fire Protection Services! Our business hours are Monday through Friday,
    8 AM to 5 PM Eastern Time. We're located at 123 Main Street, Springfield, IL 62701.

    For emergencies like fire alarm issues or sprinkler leaks, please call our emergency
    line at (555) 123-4567. For non-urgent matters, you can email us at info@abcfire.com.

    Our on-call technician John Smith can be reached after hours for critical situations.
    The backup contact is Sarah Johnson at 555-987-6543.
    """

    extractor = create_extractor(llm_enabled=True)
    result = extractor.extract(sample_transcript)

    print(json.dumps(result, indent=2, default=str))
