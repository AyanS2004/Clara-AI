"""
Changelog Generator for Clara AI.
Generates detailed changelogs for version transitions.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any


class ChangelogGenerator:
    """
    Generates structured changelogs from version diffs.
    """

    def __init__(self):
        """Initialize the changelog generator."""
        pass

    def generate(
        self,
        v1_memo: Dict,
        v2_memo: Dict,
        changes: List[Dict],
        source_files: Optional[Dict[str, str]] = None
    ) -> Dict:
        """
        Generate a comprehensive changelog.

        Args:
            v1_memo: The original v1 memo
            v2_memo: The updated v2 memo
            changes: List of changes from the merger
            source_files: Optional dict mapping version to source file

        Returns:
            Structured changelog dict
        """
        changelog = {
            "version_info": {
                "from_version": "v1",
                "to_version": "v2",
                "generated_at": datetime.utcnow().isoformat(),
                "account_id": v2_memo.get("account_id", "unknown")
            },
            "source_files": source_files or {},
            "summary": self._generate_summary(changes),
            "changes": self._format_changes(changes),
            "questions_resolved": self._extract_resolved_questions(changes),
            "new_questions": v2_memo.get("questions_or_unknowns", []),
            "statistics": self._calculate_statistics(changes),
            "impact_assessment": self._assess_impact(changes)
        }

        return changelog

    def _generate_summary(self, changes: List[Dict]) -> str:
        """Generate a human-readable summary of changes."""
        if not changes:
            return "No significant changes detected between v1 and v2."

        change_types = {}
        for change in changes:
            change_type = change.get("type", "modified")
            change_types[change_type] = change_types.get(change_type, 0) + 1

        parts = []
        if change_types.get("overwritten"):
            parts.append(f"{change_types['overwritten']} field(s) were updated with new information")
        if change_types.get("merged"):
            parts.append(f"{change_types['merged']} field(s) had items added")
        if change_types.get("updated"):
            parts.append(f"{change_types['updated']} field(s) were refined")
        if change_types.get("appended"):
            parts.append(f"{change_types['appended']} field(s) had content appended")

        summary = "Onboarding call updates: " + "; ".join(parts) + "."
        return summary

    def _format_changes(self, changes: List[Dict]) -> List[Dict]:
        """Format changes for the changelog."""
        formatted = []

        for change in changes:
            formatted_change = {
                "field": change.get("field", "unknown"),
                "change_type": change.get("type", "modified"),
                "description": self._describe_change(change),
                "reason": change.get("reason", "Updated from onboarding data")
            }

            # Include relevant details based on change type
            if change.get("old_value") is not None:
                formatted_change["previous_value"] = str(change["old_value"])
            if change.get("new_value") is not None:
                formatted_change["new_value"] = str(change["new_value"])
            if change.get("added_items"):
                formatted_change["added_items"] = change["added_items"]
            if change.get("added"):
                formatted_change["added"] = change["added"]
            if change.get("updated"):
                formatted_change["updated"] = change["updated"]
            if change.get("resolved"):
                formatted_change["resolved"] = change["resolved"]

            formatted.append(formatted_change)

        return formatted

    def _describe_change(self, change: Dict) -> str:
        """Generate a description for a single change."""
        field = change.get("field", "unknown")
        change_type = change.get("type", "modified")

        if change_type == "overwritten":
            old = change.get("old_value", "previous value")
            new = change.get("new_value", "new value")
            return f"'{field}' was updated from {old} to {new}"

        elif change_type == "merged":
            added = change.get("added_items") or change.get("added", [])
            if added:
                if isinstance(added, list) and len(added) > 0:
                    if isinstance(added[0], dict):
                        added_str = f"{len(added)} new item(s)"
                    else:
                        added_str = ", ".join(str(x) for x in added[:3])
                        if len(added) > 3:
                            added_str += f" (and {len(added) - 3} more)"
                else:
                    added_str = str(added)
                return f"'{field}' had items added: {added_str}"
            return f"'{field}' was merged with new data"

        elif change_type == "updated":
            keys = change.get("changed_keys", [])
            if keys:
                return f"'{field}' had the following updated: {', '.join(keys)}"
            resolved = change.get("resolved", [])
            if resolved:
                return f"'{field}' had {len(resolved)} question(s) resolved"
            return f"'{field}' was updated"

        elif change_type == "appended":
            return f"'{field}' had new content appended"

        return f"'{field}' was modified"

    def _extract_resolved_questions(self, changes: List[Dict]) -> List[str]:
        """Extract questions that were resolved."""
        resolved = []
        for change in changes:
            if change.get("field") == "questions_or_unknowns":
                resolved.extend(change.get("resolved", []))
        return resolved

    def _calculate_statistics(self, changes: List[Dict]) -> Dict:
        """Calculate change statistics."""
        stats = {
            "total_changes": len(changes),
            "fields_affected": len(set(c.get("field", "") for c in changes)),
            "by_type": {}
        }

        for change in changes:
            change_type = change.get("type", "modified")
            stats["by_type"][change_type] = stats["by_type"].get(change_type, 0) + 1

        return stats

    def _assess_impact(self, changes: List[Dict]) -> Dict:
        """Assess the impact of changes on the agent."""
        impact = {
            "agent_prompt_affected": False,
            "routing_affected": False,
            "hours_affected": False,
            "critical_changes": []
        }

        for change in changes:
            field = change.get("field", "")

            # Check for prompt-affecting changes
            if any(x in field for x in ["company_name", "services", "flow_summary"]):
                impact["agent_prompt_affected"] = True

            # Check for routing changes
            if "routing" in field or "contact" in field:
                impact["routing_affected"] = True
                impact["critical_changes"].append(f"Routing updated: {field}")

            # Check for hours changes
            if "business_hours" in field:
                impact["hours_affected"] = True
                impact["critical_changes"].append("Business hours updated")

        return impact


def generate_changelog(
    v1_memo: Dict,
    v2_memo: Dict,
    changes: List[Dict],
    source_files: Optional[Dict[str, str]] = None
) -> Dict:
    """
    Convenience function to generate a changelog.

    Args:
        v1_memo: The original v1 memo
        v2_memo: The updated v2 memo
        changes: List of changes from the merger
        source_files: Optional source file mapping

    Returns:
        Structured changelog dict
    """
    generator = ChangelogGenerator()
    return generator.generate(v1_memo, v2_memo, changes, source_files)


def compare_memos(v1_memo: Dict, v2_memo: Dict) -> List[Dict]:
    """
    Compare two memos and generate a diff.
    Used when changes list is not available.

    Args:
        v1_memo: The original memo
        v2_memo: The updated memo

    Returns:
        List of detected changes
    """
    changes = []

    # Compare all keys
    all_keys = set(v1_memo.keys()) | set(v2_memo.keys())
    skip_keys = {"_metadata", "version", "created_at", "updated_at", "previous_version"}

    for key in all_keys:
        if key in skip_keys:
            continue

        old_val = v1_memo.get(key)
        new_val = v2_memo.get(key)

        if old_val != new_val:
            change = {
                "field": key,
                "type": "modified",
                "old_value": _summarize(old_val),
                "new_value": _summarize(new_val),
                "reason": "Detected difference"
            }

            # Determine change type
            if old_val is None:
                change["type"] = "added"
            elif new_val is None:
                change["type"] = "removed"
            elif isinstance(old_val, list) and isinstance(new_val, list):
                change["type"] = "merged"
                added = [x for x in new_val if x not in old_val]
                removed = [x for x in old_val if x not in new_val]
                if added:
                    change["added_items"] = added
                if removed:
                    change["removed_items"] = removed
            elif isinstance(old_val, dict) and isinstance(new_val, dict):
                change["type"] = "updated"
                changed_keys = []
                for k in set(old_val.keys()) | set(new_val.keys()):
                    if old_val.get(k) != new_val.get(k):
                        changed_keys.append(k)
                change["changed_keys"] = changed_keys

            changes.append(change)

    return changes


def _summarize(value: Any) -> str:
    """Summarize a value for display."""
    if value is None:
        return "None"
    if isinstance(value, list):
        return f"[{len(value)} items]"
    if isinstance(value, dict):
        s = str(value)
        return s[:80] + "..." if len(s) > 80 else s
    s = str(value)
    return s[:80] + "..." if len(s) > 80 else s


if __name__ == "__main__":
    import json

    # Test the changelog generator
    v1_memo = {
        "account_id": "abc_fire",
        "company_name": "ABC Fire",
        "version": "v1"
    }

    v2_memo = {
        "account_id": "abc_fire",
        "company_name": "ABC Fire Protection Services",
        "version": "v2",
        "questions_or_unknowns": ["Coverage area still unclear"]
    }

    changes = [
        {
            "field": "company_name",
            "type": "overwritten",
            "old_value": "ABC Fire",
            "new_value": "ABC Fire Protection Services",
            "reason": "Onboarding provided full company name"
        },
        {
            "field": "emergency_routing_rules.contacts",
            "type": "merged",
            "added": [{"name": "Jane Doe", "phone": "555-5678"}],
            "reason": "Onboarding provided additional contact"
        },
        {
            "field": "questions_or_unknowns",
            "type": "updated",
            "resolved": ["Timezone not specified", "Company name not confirmed"],
            "reason": "Onboarding resolved questions"
        }
    ]

    changelog = generate_changelog(
        v1_memo, v2_memo, changes,
        source_files={"v1": "demo_abc.txt", "v2": "onboarding_abc.txt"}
    )

    print(json.dumps(changelog, indent=2))
