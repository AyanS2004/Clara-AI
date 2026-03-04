"""
Pytest configuration and fixtures for Clara AI tests.
"""

import pytest
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


@pytest.fixture
def sample_demo_transcript():
    """Sample demo call transcript for testing."""
    return """
    Welcome to ABC Fire Protection Services! Our business hours are Monday through Friday,
    8 AM to 5 PM Eastern Time. We're located at 123 Main Street, Springfield, IL 62701.

    For emergencies like fire alarm issues or sprinkler leaks, please call our emergency
    line at (555) 123-4567. For non-urgent matters, you can email us at info@abcfire.com.

    Our on-call technician John Smith can be reached after hours for critical situations.
    The backup contact is Sarah Johnson at 555-987-6543.

    We handle fire protection, security systems, and general facility maintenance.
    """


@pytest.fixture
def sample_onboarding_transcript():
    """Sample onboarding call transcript for testing."""
    return """
    Thank you for joining the onboarding call for ABC Fire Protection Services, LLC.

    Let me confirm your business hours: Monday through Friday, 8:00 AM to 5:00 PM Eastern.
    That's correct, and we're closed on major holidays like Christmas and Thanksgiving.

    For emergency contacts:
    - Primary: John Smith at (555) 123-4567, email jsmith@abcfire.com
    - Secondary: Sarah Johnson at (555) 987-6543, email sjohnson@abcfire.com

    Emergency situations include:
    - Fire alarm going off
    - Sprinkler system leak
    - Gas leak
    - Smoke or fire reports

    For call transfers, please try each contact twice with a 30 second wait between attempts.
    If no one answers, leave a message and we guarantee callback within 30 minutes for emergencies.
    """


@pytest.fixture
def sample_v1_memo():
    """Sample v1 account memo for testing."""
    return {
        "account_id": "abc_fire_protection_services",
        "company_name": "ABC Fire Protection Services",
        "business_hours": {
            "days": ["Monday", "Friday"],
            "start": "8 AM",
            "end": "5 PM",
            "timezone": None
        },
        "office_address": "123 Main Street, Springfield",
        "services_supported": ["fire protection", "security"],
        "emergency_definition": ["emergency", "fire alarm", "sprinkler leak"],
        "emergency_routing_rules": {
            "contacts": [
                {"name": "John Smith", "phone": "(555) 123-4567", "order": 1}
            ],
            "order": ["Contact 1: John Smith"],
            "fallback": "Leave a message and we will call back."
        },
        "non_emergency_routing_rules": {},
        "call_transfer_rules": {
            "timeout_seconds": 30,
            "retries": 2,
            "failure_message": "Unable to connect, please leave a message."
        },
        "integration_constraints": [],
        "after_hours_flow_summary": "",
        "office_hours_flow_summary": "",
        "questions_or_unknowns": [
            "Timezone not specified",
            "Full company name not confirmed",
            "Email addresses not provided"
        ],
        "notes": "",
        "version": "v1"
    }


@pytest.fixture
def sample_onboarding_data():
    """Sample onboarding extraction data for testing."""
    return {
        "data": {
            "company_name": "ABC Fire Protection Services, LLC",
            "business_hours": {
                "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "start": "8:00 AM",
                "end": "5:00 PM",
                "timezone": "America/New_York"
            },
            "services_supported": ["fire protection", "security", "facility maintenance"],
            "emergency_definition": ["fire alarm going off", "sprinkler leak", "gas leak"],
            "emergency_contacts": [
                {
                    "name": "John Smith",
                    "phone": "(555) 123-4567",
                    "email": "jsmith@abcfire.com",
                    "role": "Primary",
                    "order": 1
                },
                {
                    "name": "Sarah Johnson",
                    "phone": "(555) 987-6543",
                    "email": "sjohnson@abcfire.com",
                    "role": "Secondary",
                    "order": 2
                }
            ],
            "questions_or_unknowns": [],
            "notes": "30 minute callback guarantee for emergencies"
        }
    }


@pytest.fixture
def minimal_transcript():
    """Minimal transcript with basic info."""
    return "Contact us at 555-111-2222 for emergencies."


@pytest.fixture
def empty_transcript():
    """Empty transcript for edge case testing."""
    return ""
