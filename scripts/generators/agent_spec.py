"""
Retell Agent Specification Generator for Clara AI.
Generates Retell AI agent configurations from account memos.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict

try:
    from jinja2 import Environment, FileSystemLoader, Template
except ImportError:
    Environment = None
    FileSystemLoader = None
    Template = None


@dataclass
class ToolPlaceholder:
    """Placeholder for tool invocations."""
    name: str
    description: str
    trigger_condition: str


@dataclass
class RetellAgentSpec:
    """
    Retell AI agent specification.
    Matches the required schema from CLAUDE.md.
    """
    agent_name: str
    voice_style: str
    system_prompt: str
    key_variables: Dict[str, Any]
    tool_invocation_placeholders: List[ToolPlaceholder]
    call_transfer_protocol: str
    fallback_protocol: str
    version: str = "v1"
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        # Convert tool placeholders to dicts
        result["tool_invocation_placeholders"] = [
            asdict(t) for t in self.tool_invocation_placeholders
        ]
        return result

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)


class AgentSpecGenerator:
    """
    Generates Retell AI agent specifications from account memos.
    """

    # Default system prompt template (used if Jinja2 template not available)
    DEFAULT_PROMPT_TEMPLATE = """You are Clara, an AI voice assistant for {company_name}. You handle incoming calls professionally and efficiently.

## Company Information
- Company: {company_name}
- Address: {address}
- Services: {services}
- Business Hours: {business_hours_text}
- Timezone: {timezone}

## Your Personality
- Professional and friendly
- Clear and concise communication
- Patient and helpful
- Never mention you are an AI unless directly asked

## Call Handling Rules

### During Business Hours ({business_hours_text})
{office_hours_flow}

### After Business Hours
{after_hours_flow}

## Emergency Handling
Emergencies include: {emergency_definitions}

For emergencies:
1. Stay calm and reassuring
2. Collect: name, phone, address, and emergency description
3. Attempt to transfer to on-call: {emergency_contacts}
4. If transfer fails: "{transfer_fail_message}"

## Call Transfer Protocol
- Announce transfer before attempting
- Wait up to {transfer_timeout} seconds
- Retry up to {transfer_retries} times
- If all attempts fail, follow fallback protocol

## Important Rules
- NEVER ask more than 3 questions in a row without confirming information
- ALWAYS confirm the caller's phone number
- NEVER mention "function calls" or "tools" to the caller
- ALWAYS ask "Is there anything else I can help with?" before ending
- Keep responses concise - callers are often in urgent situations
"""

    VOICE_STYLES = {
        "professional": "Professional, clear, and confident. Moderate pace with good articulation.",
        "friendly": "Warm and approachable while remaining professional. Natural conversational tone.",
        "calm": "Soothing and reassuring. Ideal for emergency situations. Slower, deliberate pace.",
        "efficient": "Direct and to-the-point. Faster pace for routine calls."
    }

    def __init__(self, template_dir: Optional[str] = None):
        """
        Initialize the agent spec generator.

        Args:
            template_dir: Optional directory containing Jinja2 templates
        """
        self.template_dir = template_dir
        self._jinja_env = None

        if template_dir and Environment and FileSystemLoader:
            try:
                self._jinja_env = Environment(
                    loader=FileSystemLoader(template_dir),
                    trim_blocks=True,
                    lstrip_blocks=True
                )
            except Exception:
                pass

    def generate(self, account_memo: Any, voice_style: str = "professional") -> RetellAgentSpec:
        """
        Generate a Retell agent specification from an account memo.

        Args:
            account_memo: AccountMemo instance or dict
            voice_style: Voice style key

        Returns:
            RetellAgentSpec instance
        """
        # Handle both dict and AccountMemo objects
        if hasattr(account_memo, 'to_dict'):
            memo = account_memo.to_dict()
        else:
            memo = account_memo

        # Build key variables
        key_variables = self._build_key_variables(memo)

        # Generate system prompt
        system_prompt = self._generate_system_prompt(memo)

        # Build tool placeholders
        tools = self._build_tool_placeholders(memo)

        # Build protocols
        transfer_protocol = self._build_transfer_protocol(memo)
        fallback_protocol = self._build_fallback_protocol(memo)

        # Generate agent name
        company = memo.get("company_name", "Unknown")
        agent_name = f"Clara - {company}"

        spec = RetellAgentSpec(
            agent_name=agent_name,
            voice_style=self.VOICE_STYLES.get(voice_style, self.VOICE_STYLES["professional"]),
            system_prompt=system_prompt,
            key_variables=key_variables,
            tool_invocation_placeholders=tools,
            call_transfer_protocol=transfer_protocol,
            fallback_protocol=fallback_protocol,
            version=memo.get("version", "v1")
        )

        return spec

    def _build_key_variables(self, memo: Dict) -> Dict[str, Any]:
        """Build key variables for the agent."""
        bh = memo.get("business_hours", {})
        emergency_routing = memo.get("emergency_routing_rules", {})

        return {
            "timezone": bh.get("timezone", "America/New_York"),
            "business_hours": {
                "days": bh.get("days", []),
                "start": bh.get("start"),
                "end": bh.get("end")
            },
            "address": memo.get("office_address", ""),
            "emergency_routing": {
                "contacts": [
                    {"name": c.get("name"), "phone": c.get("phone")}
                    for c in emergency_routing.get("contacts", [])
                ],
                "fallback": emergency_routing.get("fallback", "")
            }
        }

    def _generate_system_prompt(self, memo: Dict) -> str:
        """Generate the system prompt for the agent."""
        # Try to use Jinja2 template if available
        if self._jinja_env:
            try:
                template = self._jinja_env.get_template("system_prompt.j2")
                return template.render(**self._prepare_template_context(memo))
            except Exception:
                pass

        # Fall back to default template
        context = self._prepare_template_context(memo)
        return self.DEFAULT_PROMPT_TEMPLATE.format(**context)

    def _prepare_template_context(self, memo: Dict) -> Dict[str, str]:
        """Prepare context variables for template rendering."""
        bh = memo.get("business_hours", {})
        days = bh.get("days", [])
        days_str = f"{days[0]} - {days[-1]}" if days else "Monday - Friday"
        hours_text = f"{days_str}, {bh.get('start', '8:00 AM')} - {bh.get('end', '5:00 PM')}"

        emergency_routing = memo.get("emergency_routing_rules", {})
        emergency_contacts = emergency_routing.get("contacts", [])
        contacts_text = ", ".join(
            f"{c.get('name', 'Unknown')} ({c.get('phone', 'N/A')})"
            for c in emergency_contacts[:3]
        ) or "on-call technician"

        transfer_rules = memo.get("call_transfer_rules", {})

        return {
            "company_name": memo.get("company_name", "[Company Name]"),
            "address": memo.get("office_address", "[Address]"),
            "services": ", ".join(memo.get("services_supported", [])) or "[Services]",
            "business_hours_text": hours_text,
            "timezone": bh.get("timezone", "America/New_York"),
            "office_hours_flow": memo.get("office_hours_flow_summary", "Follow standard office hours protocol."),
            "after_hours_flow": memo.get("after_hours_flow_summary", "Follow standard after-hours protocol."),
            "emergency_definitions": ", ".join(memo.get("emergency_definition", [])) or "urgent situations",
            "emergency_contacts": contacts_text,
            "transfer_timeout": str(transfer_rules.get("timeout_seconds", 30)),
            "transfer_retries": str(transfer_rules.get("retries", 2)),
            "transfer_fail_message": transfer_rules.get("failure_message",
                "I apologize, but I couldn't reach anyone. I've noted your information and someone will call you back shortly.")
        }

    def _build_tool_placeholders(self, memo: Dict) -> List[ToolPlaceholder]:
        """Build tool invocation placeholders."""
        tools = [
            ToolPlaceholder(
                name="transfer_call",
                description="Transfer the call to specified phone number",
                trigger_condition="When caller needs to speak with a human representative"
            ),
            ToolPlaceholder(
                name="check_business_hours",
                description="Check if current time is within business hours",
                trigger_condition="At start of call to determine routing"
            ),
            ToolPlaceholder(
                name="log_call_details",
                description="Log call information to CRM/ticketing system",
                trigger_condition="After collecting caller information"
            ),
            ToolPlaceholder(
                name="send_notification",
                description="Send SMS/email notification to on-call staff",
                trigger_condition="For emergencies when transfer fails"
            ),
        ]

        # Add service-specific tools based on services
        services = memo.get("services_supported", [])
        if any("fire" in s.lower() or "alarm" in s.lower() for s in services):
            tools.append(ToolPlaceholder(
                name="check_alarm_status",
                description="Check alarm system status for a location",
                trigger_condition="When caller reports alarm-related issue"
            ))

        return tools

    def _build_transfer_protocol(self, memo: Dict) -> str:
        """Build call transfer protocol."""
        transfer_rules = memo.get("call_transfer_rules", {})
        timeout = transfer_rules.get("timeout_seconds", 30)
        retries = transfer_rules.get("retries", 2)

        emergency_routing = memo.get("emergency_routing_rules", {})
        contacts = emergency_routing.get("contacts", [])

        contact_sequence = "\n".join(
            f"   {i+1}. {c.get('name', 'Contact ' + str(i+1))} - {c.get('phone', 'N/A')}"
            for i, c in enumerate(contacts[:3])
        ) or "   1. Primary on-call contact"

        return f"""
## Call Transfer Protocol

1. Announce transfer: "I'm going to connect you with [contact name]. Please hold for a moment."
2. Attempt transfer with {timeout}-second timeout
3. If no answer, retry up to {retries} times
4. Transfer sequence for emergencies:
{contact_sequence}

5. If all transfers fail, proceed to fallback protocol
""".strip()

    def _build_fallback_protocol(self, memo: Dict) -> str:
        """Build fallback protocol for failed transfers."""
        transfer_rules = memo.get("call_transfer_rules", {})
        fail_message = transfer_rules.get("failure_message",
            "I apologize, but I couldn't reach anyone right now.")

        emergency_routing = memo.get("emergency_routing_rules", {})
        fallback_action = emergency_routing.get("fallback",
            "Leave detailed message and assure callback")

        return f"""
## Fallback Protocol (When Transfer Fails)

1. Apologize: "{fail_message}"
2. Confirm all collected information with caller
3. Action: {fallback_action}
4. For emergencies:
   - Send immediate notification to all on-call contacts
   - Provide caller with estimated callback time (within 30 minutes)
   - Ask if there's a safe location they can wait
5. For non-emergencies:
   - Confirm callback during next business day
   - Offer to provide additional information
6. Always end with: "Is there anything else I can help with before we end the call?"
""".strip()


def generate_agent_spec(account_memo: Any, voice_style: str = "professional",
                        template_dir: Optional[str] = None) -> RetellAgentSpec:
    """
    Convenience function to generate an agent specification.

    Args:
        account_memo: AccountMemo instance or dict
        voice_style: Voice style key
        template_dir: Optional template directory

    Returns:
        RetellAgentSpec instance
    """
    generator = AgentSpecGenerator(template_dir)
    return generator.generate(account_memo, voice_style)


if __name__ == "__main__":
    # Test the generator
    from .account_memo import generate_account_memo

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
        }
    }

    memo = generate_account_memo(sample_data, "demo_abc_fire.txt")
    spec = generate_agent_spec(memo)
    print(spec.to_json())
