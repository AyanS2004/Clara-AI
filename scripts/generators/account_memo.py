"""
Account Memo Generator for Clara AI.
Generates structured account memos from extracted transcript data.
"""

import json
import hashlib
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict


@dataclass
class Contact:
    """Contact information structure."""
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    order: int = 1


@dataclass
class BusinessHours:
    """Business hours structure."""
    days: List[str] = field(default_factory=list)
    start: Optional[str] = None
    end: Optional[str] = None
    timezone: Optional[str] = None


@dataclass
class EmergencyRoutingRules:
    """Emergency routing configuration."""
    contacts: List[Contact] = field(default_factory=list)
    order: List[str] = field(default_factory=list)
    fallback: str = ""


@dataclass
class NonEmergencyRoutingRules:
    """Non-emergency routing configuration."""
    contacts: List[Contact] = field(default_factory=list)
    voicemail_enabled: bool = True
    callback_promise: str = "next business day"


@dataclass
class CallTransferRules:
    """Call transfer configuration."""
    timeout_seconds: int = 30
    retries: int = 2
    failure_message: str = "I apologize, but I'm unable to connect you right now. I've taken your information and someone will call you back as soon as possible."


@dataclass
class AccountMemo:
    """
    Complete account memo structure.
    Matches the required schema from CLAUDE.md.
    """
    account_id: str
    company_name: str
    business_hours: BusinessHours
    office_address: Optional[str] = None
    services_supported: List[str] = field(default_factory=list)
    emergency_definition: List[str] = field(default_factory=list)
    emergency_routing_rules: EmergencyRoutingRules = field(default_factory=EmergencyRoutingRules)
    non_emergency_routing_rules: NonEmergencyRoutingRules = field(default_factory=NonEmergencyRoutingRules)
    call_transfer_rules: CallTransferRules = field(default_factory=CallTransferRules)
    integration_constraints: List[str] = field(default_factory=list)
    after_hours_flow_summary: str = ""
    office_hours_flow_summary: str = ""
    questions_or_unknowns: List[str] = field(default_factory=list)
    notes: str = ""
    version: str = "v1"
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        def convert(obj):
            if hasattr(obj, '__dataclass_fields__'):
                return {k: convert(v) for k, v in asdict(obj).items()}
            elif isinstance(obj, list):
                return [convert(item) for item in obj]
            return obj
        return convert(self)

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)


class AccountMemoGenerator:
    """
    Generates structured account memos from extracted data.
    """

    DEFAULT_EMERGENCY_DEFINITIONS = [
        "Fire alarm activation",
        "Sprinkler system leak or discharge",
        "No heat in winter",
        "No AC in extreme heat",
        "Gas leak",
        "Water flooding",
        "Complete system failure",
    ]

    DEFAULT_OFFICE_HOURS_FLOW = """
1. Greeting with company name
2. Ask purpose of call
3. Collect caller name and phone number
4. Route based on request type
5. If transfer needed, attempt transfer
6. If transfer fails, take message and confirm callback
7. Ask "Is there anything else I can help with?"
8. Thank caller and end call
"""

    DEFAULT_AFTER_HOURS_FLOW = """
1. Greeting with company name and mention after-hours
2. Ask purpose of call
3. Determine if emergency or non-emergency
4. If emergency:
   - Collect name, phone, address immediately
   - Describe the emergency situation
   - Attempt transfer to on-call technician
   - If transfer fails: apologize, assure follow-up within 30 minutes
5. If non-emergency:
   - Collect name, phone, and brief description
   - Confirm follow-up during next business day
6. Ask "Is there anything else I can help with?"
7. Thank caller and end call
"""

    def __init__(self):
        """Initialize the account memo generator."""
        pass

    def generate(self, extracted_data: Dict[str, Any], source_file: Optional[str] = None) -> AccountMemo:
        """
        Generate an account memo from extracted data.

        Args:
            extracted_data: Data extracted from transcript
            source_file: Optional source file name for ID generation

        Returns:
            AccountMemo instance
        """
        data = extracted_data.get("data", extracted_data)

        # Generate account ID
        account_id = self._generate_account_id(data, source_file)

        # Build business hours
        business_hours = self._build_business_hours(data.get("business_hours", {}))

        # Build emergency routing
        emergency_routing = self._build_emergency_routing(data.get("emergency_contacts", []))

        # Build non-emergency routing
        non_emergency_routing = self._build_non_emergency_routing(
            data.get("non_emergency_contacts", [])
        )

        # Build emergency definitions
        emergency_defs = data.get("emergency_definition", [])
        if not emergency_defs:
            # Use defaults but mark as needing confirmation
            emergency_defs = self.DEFAULT_EMERGENCY_DEFINITIONS.copy()

        # Collect unknowns
        unknowns = data.get("questions_or_unknowns", [])
        if not data.get("business_hours", {}).get("timezone"):
            unknowns.append("Timezone not specified - defaulting to America/New_York")
        if not data.get("emergency_contacts"):
            unknowns.append("No emergency contacts specified")
        if not data.get("company_name"):
            unknowns.append("Company name not clearly stated")

        # Generate flow summaries
        office_flow = self._generate_office_hours_flow(data)
        after_hours_flow = self._generate_after_hours_flow(data)

        memo = AccountMemo(
            account_id=account_id,
            company_name=data.get("company_name") or "Unknown Company",
            business_hours=business_hours,
            office_address=data.get("office_address"),
            services_supported=data.get("services_supported", []),
            emergency_definition=emergency_defs,
            emergency_routing_rules=emergency_routing,
            non_emergency_routing_rules=non_emergency_routing,
            call_transfer_rules=CallTransferRules(),
            integration_constraints=data.get("integration_constraints", []),
            after_hours_flow_summary=after_hours_flow,
            office_hours_flow_summary=office_flow,
            questions_or_unknowns=unknowns,
            notes=data.get("special_instructions") or data.get("notes", ""),
        )

        return memo

    def _generate_account_id(self, data: Dict, source_file: Optional[str] = None) -> str:
        """Generate a unique account ID."""
        # Use company name if available
        company = data.get("company_name", "")
        if company:
            # Create slug from company name
            slug = company.lower()
            slug = "".join(c if c.isalnum() else "_" for c in slug)
            slug = "_".join(filter(None, slug.split("_")))[:30]
            return slug

        # Fall back to hash of source file or data
        if source_file:
            hash_input = source_file
        else:
            hash_input = json.dumps(data, sort_keys=True)

        hash_val = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        return f"account_{hash_val}"

    def _build_business_hours(self, hours_data: Dict) -> BusinessHours:
        """Build business hours from extracted data."""
        if not hours_data:
            return BusinessHours(
                days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                start="8:00 AM",
                end="5:00 PM",
                timezone="America/New_York"
            )

        return BusinessHours(
            days=hours_data.get("days", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]),
            start=hours_data.get("start", "8:00 AM"),
            end=hours_data.get("end", "5:00 PM"),
            timezone=hours_data.get("timezone", "America/New_York")
        )

    def _build_emergency_routing(self, contacts: List[Dict]) -> EmergencyRoutingRules:
        """Build emergency routing rules from contacts."""
        contact_list = []
        order_list = []

        for i, contact_data in enumerate(contacts):
            contact = Contact(
                name=contact_data.get("name"),
                phone=contact_data.get("phone"),
                email=contact_data.get("email"),
                role=contact_data.get("role"),
                order=contact_data.get("order", i + 1)
            )
            contact_list.append(contact)
            order_list.append(f"Contact {i + 1}: {contact.name or 'Unknown'}")

        return EmergencyRoutingRules(
            contacts=contact_list,
            order=order_list,
            fallback="Leave detailed voicemail and assure callback within 30 minutes"
        )

    def _build_non_emergency_routing(self, contacts: List[Dict]) -> NonEmergencyRoutingRules:
        """Build non-emergency routing rules."""
        contact_list = []
        for i, contact_data in enumerate(contacts):
            contact = Contact(
                name=contact_data.get("name"),
                phone=contact_data.get("phone"),
                email=contact_data.get("email"),
                role=contact_data.get("role"),
                order=contact_data.get("order", i + 1)
            )
            contact_list.append(contact)

        return NonEmergencyRoutingRules(
            contacts=contact_list,
            voicemail_enabled=True,
            callback_promise="next business day"
        )

    def _generate_office_hours_flow(self, data: Dict) -> str:
        """Generate office hours call flow summary."""
        company = data.get("company_name", "[Company Name]")
        services = data.get("services_supported", [])
        services_str = ", ".join(services) if services else "our services"

        return f"""
1. Greeting: "Thank you for calling {company}. How can I assist you today?"
2. Identify caller need and determine if it relates to {services_str}
3. Collect caller information:
   - Full name
   - Callback phone number
   - Brief description of the request
4. Route the call:
   - Service requests → Service department
   - Billing questions → Office staff
   - Emergency situations → Follow emergency protocol
5. If transfer needed:
   - Announce the transfer
   - Attempt connection (30 second timeout)
   - If no answer after 2 attempts, take a message
6. Confirm next steps with caller
7. Ask "Is there anything else I can help you with today?"
8. Thank the caller and end: "Thank you for calling {company}. Have a great day!"
""".strip()

    def _generate_after_hours_flow(self, data: Dict) -> str:
        """Generate after-hours call flow summary."""
        company = data.get("company_name", "[Company Name]")
        emergency_defs = data.get("emergency_definition", self.DEFAULT_EMERGENCY_DEFINITIONS)
        emergency_examples = ", ".join(emergency_defs[:3]) if emergency_defs else "fire alarm, sprinkler leak, no heat"

        return f"""
1. Greeting: "Thank you for calling {company}. Our office is currently closed."
2. Immediately ask: "Is this an emergency situation?"
3. Define emergency if needed: "{emergency_examples}"

IF EMERGENCY:
4a. Collect information urgently:
    - Full name
    - Callback phone number
    - Service address
    - Nature of emergency
5a. Attempt to transfer to on-call technician
6a. If transfer fails:
    - "I apologize, I couldn't reach our on-call technician immediately."
    - "I have all your information and someone will call you back within 30 minutes."
    - "Is there a safe place you can wait?"

IF NOT EMERGENCY:
4b. Collect information:
    - Full name
    - Callback phone number
    - Brief description of the need
5b. Confirm: "Someone will contact you during our next business day."

7. Ask "Is there anything else I can help you with?"
8. Thank the caller: "Thank you for calling {company}. Stay safe!"
""".strip()


def generate_account_memo(extracted_data: Dict[str, Any], source_file: Optional[str] = None) -> AccountMemo:
    """
    Convenience function to generate an account memo.

    Args:
        extracted_data: Data extracted from transcript
        source_file: Optional source file name

    Returns:
        AccountMemo instance
    """
    generator = AccountMemoGenerator()
    return generator.generate(extracted_data, source_file)


if __name__ == "__main__":
    # Test the generator
    sample_data = {
        "data": {
            "company_name": "ABC Fire Protection",
            "business_hours": {
                "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "start": "8:00 AM",
                "end": "5:00 PM",
                "timezone": "America/New_York"
            },
            "office_address": "123 Main Street, Springfield, IL 62701",
            "services_supported": ["fire protection", "sprinkler systems", "fire alarms"],
            "emergency_definition": ["fire alarm activation", "sprinkler leak", "system failure"],
            "emergency_contacts": [
                {"name": "John Smith", "phone": "(555) 123-4567", "role": "On-call Technician", "order": 1},
                {"name": "Sarah Johnson", "phone": "(555) 987-6543", "role": "Backup", "order": 2}
            ],
            "questions_or_unknowns": ["Specific coverage area not mentioned"]
        }
    }

    memo = generate_account_memo(sample_data, "demo_abc_fire.txt")
    print(memo.to_json())
