"""
Memo Merger for Clara AI.
Merges v1 account memo with onboarding data to produce v2.
"""

import copy
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple


class MemoMerger:
    """
    Merges v1 account memo with updates from onboarding to create v2.
    Implements smart merging with conflict resolution.
    """

    # Fields that should be overwritten completely
    OVERWRITE_FIELDS = {
        "company_name",
        "office_address",
        "business_hours",
    }

    # Fields that should be merged (union)
    MERGE_FIELDS = {
        "services_supported",
        "emergency_definition",
        "integration_constraints",
    }

    # Fields with nested contact lists
    CONTACT_FIELDS = {
        "emergency_routing_rules",
        "non_emergency_routing_rules",
    }

    # Fields to preserve from v1 unless explicitly updated
    PRESERVE_FIELDS = {
        "call_transfer_rules",
    }

    def __init__(self):
        """Initialize the merger."""
        self.changes: List[Dict] = []

    def merge(self, v1_memo: Dict, onboarding_data: Dict) -> Tuple[Dict, List[Dict]]:
        """
        Merge v1 memo with onboarding data to produce v2.

        Args:
            v1_memo: The v1 account memo
            onboarding_data: Extracted data from onboarding call

        Returns:
            Tuple of (v2_memo, list of changes)
        """
        self.changes = []
        v2_memo = copy.deepcopy(v1_memo)

        # Get the data payload
        updates = onboarding_data.get("data", onboarding_data)

        # Process each field type
        self._merge_overwrite_fields(v2_memo, updates)
        self._merge_union_fields(v2_memo, updates)
        self._merge_contact_fields(v2_memo, updates)
        self._merge_preserve_fields(v2_memo, updates)
        self._merge_flow_summaries(v2_memo, updates)
        self._merge_questions(v2_memo, updates)
        self._merge_notes(v2_memo, updates)

        # Update version and timestamp
        v2_memo["version"] = "v2"
        v2_memo["updated_at"] = datetime.utcnow().isoformat()
        v2_memo["previous_version"] = "v1"

        return v2_memo, self.changes

    def _merge_overwrite_fields(self, v2_memo: Dict, updates: Dict):
        """Handle fields that should be completely overwritten."""
        for field in self.OVERWRITE_FIELDS:
            if field in updates and updates[field]:
                old_value = v2_memo.get(field)
                new_value = updates[field]

                if self._values_differ(old_value, new_value):
                    v2_memo[field] = new_value
                    self.changes.append({
                        "field": field,
                        "type": "overwritten",
                        "old_value": self._summarize_value(old_value),
                        "new_value": self._summarize_value(new_value),
                        "reason": "Onboarding provided updated information"
                    })

    def _merge_union_fields(self, v2_memo: Dict, updates: Dict):
        """Handle list fields that should be merged (union)."""
        for field in self.MERGE_FIELDS:
            if field in updates and updates[field]:
                old_list = v2_memo.get(field, []) or []
                new_items = updates[field] or []

                # Create union, preserving order (old first, then new)
                combined = list(old_list)
                added = []
                for item in new_items:
                    if item not in combined:
                        combined.append(item)
                        added.append(item)

                if added:
                    v2_memo[field] = combined
                    self.changes.append({
                        "field": field,
                        "type": "merged",
                        "old_value": old_list,
                        "new_value": combined,
                        "added_items": added,
                        "reason": "Onboarding added new items"
                    })

    def _merge_contact_fields(self, v2_memo: Dict, updates: Dict):
        """Handle contact-related fields with special merging logic."""
        # Emergency routing
        if "emergency_contacts" in updates and updates["emergency_contacts"]:
            self._merge_emergency_routing(v2_memo, updates["emergency_contacts"])

        # Non-emergency routing
        if "non_emergency_contacts" in updates and updates["non_emergency_contacts"]:
            self._merge_non_emergency_routing(v2_memo, updates["non_emergency_contacts"])

    def _merge_emergency_routing(self, v2_memo: Dict, new_contacts: List[Dict]):
        """Merge emergency routing contacts."""
        routing = v2_memo.get("emergency_routing_rules", {})
        old_contacts = routing.get("contacts", [])

        # Index existing contacts by phone
        existing_by_phone = {}
        for contact in old_contacts:
            phone = self._normalize_phone(contact.get("phone", ""))
            if phone:
                existing_by_phone[phone] = contact

        # Merge new contacts
        merged_contacts = list(old_contacts)
        added = []
        updated = []

        for new_contact in new_contacts:
            phone = self._normalize_phone(new_contact.get("phone", ""))
            if phone in existing_by_phone:
                # Update existing contact
                old = existing_by_phone[phone]
                changes_made = []
                for key in ["name", "role", "email"]:
                    if new_contact.get(key) and new_contact[key] != old.get(key):
                        old[key] = new_contact[key]
                        changes_made.append(key)
                if changes_made:
                    updated.append({"phone": phone, "fields": changes_made})
            else:
                # Add new contact
                merged_contacts.append(new_contact)
                added.append(new_contact)

        if added or updated:
            routing["contacts"] = merged_contacts
            # Rebuild order list
            routing["order"] = [
                f"Contact {i+1}: {c.get('name', 'Unknown')}"
                for i, c in enumerate(merged_contacts)
            ]
            v2_memo["emergency_routing_rules"] = routing

            self.changes.append({
                "field": "emergency_routing_rules.contacts",
                "type": "merged",
                "added": added,
                "updated": updated,
                "reason": "Onboarding provided contact updates"
            })

    def _merge_non_emergency_routing(self, v2_memo: Dict, new_contacts: List[Dict]):
        """Merge non-emergency routing contacts."""
        routing = v2_memo.get("non_emergency_routing_rules", {})
        old_contacts = routing.get("contacts", [])

        # Similar logic to emergency routing
        existing_by_phone = {}
        for contact in old_contacts:
            phone = self._normalize_phone(contact.get("phone", ""))
            if phone:
                existing_by_phone[phone] = contact

        merged_contacts = list(old_contacts)
        added = []

        for new_contact in new_contacts:
            phone = self._normalize_phone(new_contact.get("phone", ""))
            if phone and phone not in existing_by_phone:
                merged_contacts.append(new_contact)
                added.append(new_contact)

        if added:
            routing["contacts"] = merged_contacts
            v2_memo["non_emergency_routing_rules"] = routing

            self.changes.append({
                "field": "non_emergency_routing_rules.contacts",
                "type": "merged",
                "added": added,
                "reason": "Onboarding provided additional contacts"
            })

    def _merge_preserve_fields(self, v2_memo: Dict, updates: Dict):
        """Handle fields that should be preserved unless explicitly updated."""
        for field in self.PRESERVE_FIELDS:
            if field in updates and updates[field]:
                # Only update if there are actual changes
                old_value = v2_memo.get(field, {})
                new_value = updates[field]

                if isinstance(new_value, dict) and isinstance(old_value, dict):
                    # Merge dict fields
                    merged = copy.deepcopy(old_value)
                    changes_made = []
                    for key, value in new_value.items():
                        if value and value != old_value.get(key):
                            merged[key] = value
                            changes_made.append(key)

                    if changes_made:
                        v2_memo[field] = merged
                        self.changes.append({
                            "field": field,
                            "type": "updated",
                            "changed_keys": changes_made,
                            "reason": "Onboarding refined configuration"
                        })

    def _merge_flow_summaries(self, v2_memo: Dict, updates: Dict):
        """Merge call flow summaries."""
        for field in ["office_hours_flow_summary", "after_hours_flow_summary"]:
            if field in updates and updates[field]:
                old_value = v2_memo.get(field, "")
                new_value = updates[field]

                if new_value and new_value != old_value:
                    v2_memo[field] = new_value
                    self.changes.append({
                        "field": field,
                        "type": "updated",
                        "old_value": old_value[:100] + "..." if len(old_value) > 100 else old_value,
                        "new_value": new_value[:100] + "..." if len(new_value) > 100 else new_value,
                        "reason": "Onboarding provided refined flow"
                    })

    def _merge_questions(self, v2_memo: Dict, updates: Dict):
        """Handle questions_or_unknowns field."""
        old_questions = set(v2_memo.get("questions_or_unknowns", []))

        # Questions that have been resolved by onboarding
        resolved = []

        # Check which old questions might be resolved
        if updates.get("company_name"):
            for q in list(old_questions):
                if "company name" in q.lower():
                    old_questions.discard(q)
                    resolved.append(q)

        if updates.get("business_hours", {}).get("timezone"):
            for q in list(old_questions):
                if "timezone" in q.lower():
                    old_questions.discard(q)
                    resolved.append(q)

        if updates.get("emergency_contacts"):
            for q in list(old_questions):
                if "contact" in q.lower() or "emergency" in q.lower():
                    old_questions.discard(q)
                    resolved.append(q)

        # Add any new questions from onboarding
        new_questions = updates.get("questions_or_unknowns", [])
        added = []
        for q in new_questions:
            if q not in old_questions:
                old_questions.add(q)
                added.append(q)

        v2_memo["questions_or_unknowns"] = list(old_questions)

        if resolved or added:
            self.changes.append({
                "field": "questions_or_unknowns",
                "type": "updated",
                "resolved": resolved,
                "added": added,
                "reason": "Onboarding resolved some questions"
            })

    def _merge_notes(self, v2_memo: Dict, updates: Dict):
        """Merge notes field."""
        if updates.get("notes") or updates.get("special_instructions"):
            old_notes = v2_memo.get("notes", "")
            new_notes = updates.get("notes", "") or updates.get("special_instructions", "")

            if new_notes and new_notes not in old_notes:
                combined = f"{old_notes}\n\n[From Onboarding]\n{new_notes}".strip()
                v2_memo["notes"] = combined

                self.changes.append({
                    "field": "notes",
                    "type": "appended",
                    "added_content": new_notes[:100] + "..." if len(new_notes) > 100 else new_notes,
                    "reason": "Onboarding added additional notes"
                })

    def _values_differ(self, old: Any, new: Any) -> bool:
        """Check if two values are different."""
        if old is None and new is None:
            return False
        if old is None or new is None:
            return True
        if isinstance(old, dict) and isinstance(new, dict):
            return old != new
        return str(old) != str(new)

    def _summarize_value(self, value: Any) -> str:
        """Create a summary of a value for changelog."""
        if value is None:
            return "None"
        if isinstance(value, dict):
            return str(value)[:100] + "..." if len(str(value)) > 100 else str(value)
        if isinstance(value, list):
            return f"[{len(value)} items]"
        return str(value)

    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number for comparison."""
        import re
        return re.sub(r"[^\d]", "", phone)


def merge_memos(v1_memo: Dict, onboarding_data: Dict) -> Tuple[Dict, List[Dict]]:
    """
    Convenience function to merge memos.

    Args:
        v1_memo: The v1 account memo
        onboarding_data: Extracted data from onboarding

    Returns:
        Tuple of (v2_memo, changes)
    """
    merger = MemoMerger()
    return merger.merge(v1_memo, onboarding_data)


if __name__ == "__main__":
    import json

    # Test the merger
    v1_memo = {
        "account_id": "abc_fire",
        "company_name": "ABC Fire",
        "business_hours": {
            "days": ["Monday", "Friday"],
            "start": "9 AM",
            "end": "5 PM",
            "timezone": None
        },
        "services_supported": ["fire protection"],
        "emergency_definition": ["fire alarm"],
        "emergency_routing_rules": {
            "contacts": [
                {"name": "John", "phone": "555-1234", "order": 1}
            ],
            "order": ["Contact 1: John"],
            "fallback": ""
        },
        "questions_or_unknowns": [
            "Timezone not specified",
            "Full company name not confirmed"
        ],
        "notes": "",
        "version": "v1"
    }

    onboarding = {
        "data": {
            "company_name": "ABC Fire Protection Services",
            "business_hours": {
                "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "start": "8 AM",
                "end": "5 PM",
                "timezone": "America/New_York"
            },
            "services_supported": ["fire alarms", "sprinkler systems"],
            "emergency_contacts": [
                {"name": "John Smith", "phone": "555-1234", "role": "Primary", "order": 1},
                {"name": "Jane Doe", "phone": "555-5678", "role": "Backup", "order": 2}
            ],
            "notes": "Prefer text messages for non-urgent matters"
        }
    }

    v2_memo, changes = merge_memos(v1_memo, onboarding)

    print("=== V2 Memo ===")
    print(json.dumps(v2_memo, indent=2))
    print("\n=== Changes ===")
    print(json.dumps(changes, indent=2))
