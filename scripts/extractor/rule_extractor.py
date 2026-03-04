"""
Rule-based extractor for transcript field extraction.
Uses regex patterns to extract common fields as a fallback when LLM is unavailable.
"""

import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


@dataclass
class ExtractionResult:
    """Result of a field extraction attempt."""
    value: Any
    confidence: float  # 0.0 to 1.0
    source: str  # The text that matched
    method: str = "rule"


class RuleBasedExtractor:
    """
    Extracts structured data from transcripts using regex patterns.
    Designed as a fallback/validation layer for LLM extraction.
    """

    # Common business hour patterns
    HOUR_PATTERNS = [
        r"(?:open|hours?|business hours?)[:\s]+(\d{1,2}(?::\d{2})?\s*(?:am|pm|AM|PM)?)\s*(?:to|-|until|through)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm|AM|PM)?)",
        r"(\d{1,2}(?::\d{2})?\s*(?:am|pm|AM|PM)?)\s*(?:to|-|until)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm|AM|PM)?)\s*(?:business|office|work)",
        r"(?:from\s+)?(\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?)\s*(?:to|-|until|through)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?)",
    ]

    # Day patterns
    DAY_PATTERNS = [
        r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:\s*(?:through|to|-)\s*(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))?",
        r"(?:mon|tue|wed|thu|fri|sat|sun)(?:\s*(?:through|to|-)\s*(?:mon|tue|wed|thu|fri|sat|sun))?",
        r"weekdays?",
        r"(?:7\s*days?\s*a\s*week|every\s*day)",
    ]

    # Phone patterns
    PHONE_PATTERNS = [
        r"\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
        r"\d{3}[-.\s]\d{3}[-.\s]\d{4}",
        r"\+1[-.\s]?\d{3}[-.\s]?\d{3}[-.\s]?\d{4}",
    ]

    # Email patterns
    EMAIL_PATTERN = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"

    # Address patterns
    ADDRESS_PATTERNS = [
        r"\d+\s+[\w\s]+(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|way|court|ct|place|pl)[,.\s]+[\w\s]+,?\s*[A-Z]{2}\s*\d{5}(?:-\d{4})?",
        r"\d+\s+[\w\s]+(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln)[,.\s]+[\w\s]+",
    ]

    # Timezone patterns
    TIMEZONE_PATTERNS = [
        r"(?:eastern|pacific|central|mountain)\s*(?:standard\s*)?(?:time)?",
        r"(?:EST|PST|CST|MST|EDT|PDT|CDT|MDT)",
        r"(?:ET|PT|CT|MT)",
    ]

    # Service type keywords
    SERVICE_KEYWORDS = {
        "fire protection": ["fire", "sprinkler", "suppression", "extinguisher", "fire alarm"],
        "electrical": ["electrical", "wiring", "electrician", "power", "circuit"],
        "hvac": ["hvac", "heating", "cooling", "air conditioning", "ac unit", "furnace"],
        "plumbing": ["plumbing", "plumber", "pipe", "drain", "water heater"],
        "security": ["security", "alarm", "surveillance", "access control", "monitoring"],
        "facility maintenance": ["maintenance", "facility", "building", "repair", "janitorial"],
    }

    # Emergency indicators
    EMERGENCY_KEYWORDS = [
        "emergency", "urgent", "critical", "life safety", "fire", "flood",
        "no heat", "no ac", "no power", "water leak", "gas leak", "smoke",
        "alarm going off", "system down", "immediate"
    ]

    def __init__(self):
        """Initialize the rule-based extractor."""
        self._compile_patterns()

    def _compile_patterns(self):
        """Pre-compile regex patterns for efficiency."""
        self.compiled_hours = [re.compile(p, re.IGNORECASE) for p in self.HOUR_PATTERNS]
        self.compiled_days = [re.compile(p, re.IGNORECASE) for p in self.DAY_PATTERNS]
        self.compiled_phones = [re.compile(p) for p in self.PHONE_PATTERNS]
        self.compiled_email = re.compile(self.EMAIL_PATTERN, re.IGNORECASE)
        self.compiled_addresses = [re.compile(p, re.IGNORECASE) for p in self.ADDRESS_PATTERNS]
        self.compiled_timezones = [re.compile(p, re.IGNORECASE) for p in self.TIMEZONE_PATTERNS]

    def extract_all(self, transcript: str) -> Dict[str, Any]:
        """
        Extract all available fields from a transcript.

        Args:
            transcript: The raw transcript text

        Returns:
            Dictionary of extracted fields with confidence scores
        """
        results = {
            "company_name": self.extract_company_name(transcript),
            "business_hours": self.extract_business_hours(transcript),
            "phone_numbers": self.extract_phone_numbers(transcript),
            "emails": self.extract_emails(transcript),
            "address": self.extract_address(transcript),
            "timezone": self.extract_timezone(transcript),
            "services": self.extract_services(transcript),
            "emergency_keywords": self.extract_emergency_indicators(transcript),
            "contacts": self.extract_contact_names(transcript),
        }
        return results

    def extract_company_name(self, transcript: str) -> Optional[ExtractionResult]:
        """
        Extract company name from transcript.
        Looks for patterns like "company name is X" or "we are X".
        """
        patterns = [
            r"(?:company|business|we're|we are|this is)\s+(?:called\s+)?([A-Z][A-Za-z0-9\s&]+?)(?:\.|,|\s+(?:and|located|based))",
            r"(?:welcome to|thank you for calling)\s+([A-Z][A-Za-z0-9\s&]+?)(?:\.|,|!|\s+(?:how|what))",
            r"([A-Z][A-Za-z0-9\s&]+?)(?:\s+(?:fire protection|electrical|hvac|plumbing|services?))",
        ]

        for pattern in patterns:
            match = re.search(pattern, transcript, re.IGNORECASE)
            if match:
                name = match.group(1).strip()
                if len(name) > 2 and len(name) < 100:
                    return ExtractionResult(
                        value=name,
                        confidence=0.7,
                        source=match.group(0)
                    )
        return None

    def extract_business_hours(self, transcript: str) -> Optional[ExtractionResult]:
        """Extract business hours from transcript."""
        hours_data = {"days": [], "start": None, "end": None}
        confidence = 0.0
        source_texts = []

        # Extract time range
        for pattern in self.compiled_hours:
            match = pattern.search(transcript)
            if match:
                hours_data["start"] = self._normalize_time(match.group(1))
                hours_data["end"] = self._normalize_time(match.group(2))
                confidence = max(confidence, 0.8)
                source_texts.append(match.group(0))
                break

        # Extract days
        for pattern in self.compiled_days:
            matches = pattern.findall(transcript)
            if matches:
                hours_data["days"] = self._normalize_days(matches)
                confidence = max(confidence, 0.6)
                source_texts.extend(matches)

        if hours_data["start"] or hours_data["days"]:
            return ExtractionResult(
                value=hours_data,
                confidence=confidence,
                source="; ".join(source_texts[:3])
            )
        return None

    def extract_phone_numbers(self, transcript: str) -> List[ExtractionResult]:
        """Extract all phone numbers from transcript."""
        results = []
        seen = set()

        for pattern in self.compiled_phones:
            matches = pattern.findall(transcript)
            for match in matches:
                normalized = re.sub(r"[^\d]", "", match)
                if normalized not in seen and len(normalized) >= 10:
                    seen.add(normalized)
                    results.append(ExtractionResult(
                        value=self._format_phone(normalized),
                        confidence=0.9,
                        source=match
                    ))
        return results

    def extract_emails(self, transcript: str) -> List[ExtractionResult]:
        """Extract email addresses from transcript."""
        results = []
        matches = self.compiled_email.findall(transcript)
        seen = set()

        for match in matches:
            email = match.lower()
            if email not in seen:
                seen.add(email)
                results.append(ExtractionResult(
                    value=email,
                    confidence=0.95,
                    source=match
                ))
        return results

    def extract_address(self, transcript: str) -> Optional[ExtractionResult]:
        """Extract physical address from transcript."""
        for pattern in self.compiled_addresses:
            match = pattern.search(transcript)
            if match:
                return ExtractionResult(
                    value=match.group(0).strip(),
                    confidence=0.75,
                    source=match.group(0)
                )
        return None

    def extract_timezone(self, transcript: str) -> Optional[ExtractionResult]:
        """Extract timezone from transcript."""
        timezone_map = {
            "eastern": "America/New_York",
            "pacific": "America/Los_Angeles",
            "central": "America/Chicago",
            "mountain": "America/Denver",
            "est": "America/New_York",
            "pst": "America/Los_Angeles",
            "cst": "America/Chicago",
            "mst": "America/Denver",
            "edt": "America/New_York",
            "pdt": "America/Los_Angeles",
            "cdt": "America/Chicago",
            "mdt": "America/Denver",
            "et": "America/New_York",
            "pt": "America/Los_Angeles",
            "ct": "America/Chicago",
            "mt": "America/Denver",
        }

        for pattern in self.compiled_timezones:
            match = pattern.search(transcript)
            if match:
                tz_text = match.group(0).lower().replace(" ", "").replace("time", "").replace("standard", "")
                for key, value in timezone_map.items():
                    if key in tz_text:
                        return ExtractionResult(
                            value=value,
                            confidence=0.85,
                            source=match.group(0)
                        )
        return None

    def extract_services(self, transcript: str) -> List[ExtractionResult]:
        """Extract service types mentioned in transcript."""
        results = []
        transcript_lower = transcript.lower()

        for service_type, keywords in self.SERVICE_KEYWORDS.items():
            for keyword in keywords:
                if keyword in transcript_lower:
                    results.append(ExtractionResult(
                        value=service_type,
                        confidence=0.8,
                        source=keyword
                    ))
                    break  # Only add each service type once
        return results

    def extract_emergency_indicators(self, transcript: str) -> List[ExtractionResult]:
        """Extract emergency-related keywords and phrases."""
        results = []
        transcript_lower = transcript.lower()

        for keyword in self.EMERGENCY_KEYWORDS:
            if keyword in transcript_lower:
                # Find the sentence containing the keyword
                pattern = rf"[^.]*{re.escape(keyword)}[^.]*\."
                match = re.search(pattern, transcript_lower)
                source = match.group(0) if match else keyword

                results.append(ExtractionResult(
                    value=keyword,
                    confidence=0.7,
                    source=source[:100]
                ))
        return results

    def extract_contact_names(self, transcript: str) -> List[ExtractionResult]:
        """Extract contact names mentioned in transcript."""
        results = []

        # Patterns for names with roles
        patterns = [
            r"(?:contact|call|reach|speak (?:to|with))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:is|will be)\s+(?:on call|available|the contact)",
            r"(?:owner|manager|supervisor|director|lead|technician)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
            r"(?:my name is|I'm|this is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        ]

        seen = set()
        for pattern in patterns:
            matches = re.findall(pattern, transcript)
            for match in matches:
                name = match.strip()
                if name.lower() not in seen and len(name) > 1:
                    seen.add(name.lower())
                    results.append(ExtractionResult(
                        value=name,
                        confidence=0.6,
                        source=match
                    ))
        return results

    def _normalize_time(self, time_str: str) -> str:
        """Normalize time string to HH:MM AM/PM format."""
        time_str = time_str.strip().upper()
        time_str = time_str.replace(".", "")

        # Handle cases like "8" or "8am" without minutes
        if ":" not in time_str:
            match = re.match(r"(\d{1,2})\s*(AM|PM)?", time_str)
            if match:
                hour = match.group(1)
                period = match.group(2) or ""
                return f"{hour}:00 {period}".strip()

        return time_str

    def _normalize_days(self, day_matches: List[str]) -> List[str]:
        """Normalize day strings to full day names."""
        day_map = {
            "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday",
            "thu": "Thursday", "fri": "Friday", "sat": "Saturday",
            "sun": "Sunday", "monday": "Monday", "tuesday": "Tuesday",
            "wednesday": "Wednesday", "thursday": "Thursday",
            "friday": "Friday", "saturday": "Saturday", "sunday": "Sunday"
        }

        days = []
        for match in day_matches:
            match_lower = match.lower()
            if "weekday" in match_lower:
                days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            elif "7 days" in match_lower or "every day" in match_lower:
                days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            else:
                # Handle ranges like "Monday through Friday"
                range_match = re.search(r"(\w+)\s*(?:through|to|-)\s*(\w+)", match_lower)
                if range_match:
                    start_day = day_map.get(range_match.group(1)[:3])
                    end_day = day_map.get(range_match.group(2)[:3])
                    if start_day and end_day:
                        all_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
                        start_idx = all_days.index(start_day)
                        end_idx = all_days.index(end_day)
                        days = all_days[start_idx:end_idx + 1]
                else:
                    # Single day
                    for abbrev, full in day_map.items():
                        if abbrev in match_lower:
                            if full not in days:
                                days.append(full)
                            break
        return days

    def _format_phone(self, digits: str) -> str:
        """Format phone number as (XXX) XXX-XXXX."""
        if len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        elif len(digits) == 11 and digits[0] == "1":
            return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
        return digits


if __name__ == "__main__":
    # Test the extractor
    sample_transcript = """
    Welcome to ABC Fire Protection Services! Our business hours are Monday through Friday,
    8 AM to 5 PM Eastern Time. We're located at 123 Main Street, Springfield, IL 62701.

    For emergencies like fire alarm issues or sprinkler leaks, please call our emergency
    line at (555) 123-4567. For non-urgent matters, you can email us at info@abcfire.com.

    Our on-call technician John Smith can be reached after hours for critical situations.
    """

    extractor = RuleBasedExtractor()
    results = extractor.extract_all(sample_transcript)

    import json
    print(json.dumps({k: v.value if isinstance(v, ExtractionResult) else
                      [r.value for r in v] if isinstance(v, list) else v
                      for k, v in results.items()}, indent=2))
