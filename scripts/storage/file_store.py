"""
File storage operations for Clara AI.
Handles saving and loading account memos and agent specs.
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union


class FileStore:
    """
    Manages file storage for account data, agent specs, and changelogs.
    """

    def __init__(self, base_dir: Union[str, Path] = "outputs/accounts"):
        """
        Initialize the file store.

        Args:
            base_dir: Base directory for storing account data
        """
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def get_account_dir(self, account_id: str, version: str = "v1") -> Path:
        """Get the directory path for an account version."""
        return self.base_dir / account_id / version

    def save_account_memo(self, account_id: str, memo: Any, version: str = "v1") -> Path:
        """
        Save an account memo to disk.

        Args:
            account_id: The account identifier
            memo: AccountMemo instance or dict
            version: Version string (v1, v2, etc.)

        Returns:
            Path to the saved file
        """
        account_dir = self.get_account_dir(account_id, version)
        account_dir.mkdir(parents=True, exist_ok=True)

        # Convert to dict if needed
        if hasattr(memo, 'to_dict'):
            data = memo.to_dict()
        else:
            data = memo

        # Add metadata
        data['_metadata'] = {
            'saved_at': datetime.utcnow().isoformat(),
            'version': version,
            'account_id': account_id
        }

        file_path = account_dir / "account_memo.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return file_path

    def save_agent_spec(self, account_id: str, spec: Any, version: str = "v1") -> Path:
        """
        Save an agent specification to disk.

        Args:
            account_id: The account identifier
            spec: RetellAgentSpec instance or dict
            version: Version string

        Returns:
            Path to the saved file
        """
        account_dir = self.get_account_dir(account_id, version)
        account_dir.mkdir(parents=True, exist_ok=True)

        # Convert to dict if needed
        if hasattr(spec, 'to_dict'):
            data = spec.to_dict()
        else:
            data = spec

        # Add metadata
        data['_metadata'] = {
            'saved_at': datetime.utcnow().isoformat(),
            'version': version,
            'account_id': account_id
        }

        file_path = account_dir / "agent_spec.json"
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return file_path

    def save_changelog(self, account_id: str, changelog: Dict, version: str = "v2") -> tuple:
        """
        Save changelog in both JSON and Markdown formats.

        Args:
            account_id: The account identifier
            changelog: Changelog data
            version: Version string

        Returns:
            Tuple of (json_path, md_path)
        """
        account_dir = self.get_account_dir(account_id, version)
        account_dir.mkdir(parents=True, exist_ok=True)

        # Save JSON
        json_path = account_dir / "changelog.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(changelog, f, indent=2, ensure_ascii=False)

        # Save Markdown
        md_content = self._changelog_to_markdown(changelog, account_id, version)
        md_path = account_dir / "changelog.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)

        return json_path, md_path

    def load_account_memo(self, account_id: str, version: str = "v1") -> Optional[Dict]:
        """
        Load an account memo from disk.

        Args:
            account_id: The account identifier
            version: Version string

        Returns:
            Account memo dict or None if not found
        """
        file_path = self.get_account_dir(account_id, version) / "account_memo.json"
        if not file_path.exists():
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def load_agent_spec(self, account_id: str, version: str = "v1") -> Optional[Dict]:
        """
        Load an agent specification from disk.

        Args:
            account_id: The account identifier
            version: Version string

        Returns:
            Agent spec dict or None if not found
        """
        file_path = self.get_account_dir(account_id, version) / "agent_spec.json"
        if not file_path.exists():
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def load_changelog(self, account_id: str, version: str = "v2") -> Optional[Dict]:
        """
        Load a changelog from disk.

        Args:
            account_id: The account identifier
            version: Version string

        Returns:
            Changelog dict or None if not found
        """
        file_path = self.get_account_dir(account_id, version) / "changelog.json"
        if not file_path.exists():
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def list_accounts(self) -> List[str]:
        """List all account IDs in the store."""
        if not self.base_dir.exists():
            return []
        return [d.name for d in self.base_dir.iterdir() if d.is_dir()]

    def list_versions(self, account_id: str) -> List[str]:
        """List all versions for an account."""
        account_dir = self.base_dir / account_id
        if not account_dir.exists():
            return []
        return sorted([d.name for d in account_dir.iterdir() if d.is_dir()])

    def account_exists(self, account_id: str, version: str = "v1") -> bool:
        """Check if an account version exists."""
        memo_path = self.get_account_dir(account_id, version) / "account_memo.json"
        return memo_path.exists()

    def delete_account(self, account_id: str) -> bool:
        """
        Delete an entire account and all its versions.

        Args:
            account_id: The account identifier

        Returns:
            True if deleted, False if not found
        """
        account_dir = self.base_dir / account_id
        if account_dir.exists():
            shutil.rmtree(account_dir)
            return True
        return False

    def delete_version(self, account_id: str, version: str) -> bool:
        """
        Delete a specific version of an account.

        Args:
            account_id: The account identifier
            version: Version string

        Returns:
            True if deleted, False if not found
        """
        version_dir = self.get_account_dir(account_id, version)
        if version_dir.exists():
            shutil.rmtree(version_dir)
            return True
        return False

    def get_latest_version(self, account_id: str) -> Optional[str]:
        """Get the latest version for an account."""
        versions = self.list_versions(account_id)
        return versions[-1] if versions else None

    def copy_version(self, account_id: str, from_version: str, to_version: str) -> Path:
        """
        Copy a version to create a new version.

        Args:
            account_id: The account identifier
            from_version: Source version
            to_version: Target version

        Returns:
            Path to the new version directory
        """
        from_dir = self.get_account_dir(account_id, from_version)
        to_dir = self.get_account_dir(account_id, to_version)

        if not from_dir.exists():
            raise FileNotFoundError(f"Source version {from_version} not found")

        if to_dir.exists():
            shutil.rmtree(to_dir)

        shutil.copytree(from_dir, to_dir)
        return to_dir

    def _changelog_to_markdown(self, changelog: Dict, account_id: str, version: str) -> str:
        """Convert changelog dict to Markdown format."""
        lines = [
            f"# Changelog: {account_id}",
            f"## Version: {version}",
            f"**Generated:** {datetime.utcnow().isoformat()}",
            "",
            "---",
            ""
        ]

        # Summary
        if changelog.get("summary"):
            lines.extend([
                "## Summary",
                changelog["summary"],
                ""
            ])

        # Changes
        changes = changelog.get("changes", [])
        if changes:
            lines.extend([
                "## Changes",
                ""
            ])
            for change in changes:
                field = change.get("field", "unknown")
                change_type = change.get("type", "modified")
                old_val = change.get("old_value", "N/A")
                new_val = change.get("new_value", "N/A")
                reason = change.get("reason", "")

                lines.append(f"### {field}")
                lines.append(f"- **Type:** {change_type}")
                lines.append(f"- **Old Value:** `{old_val}`")
                lines.append(f"- **New Value:** `{new_val}`")
                if reason:
                    lines.append(f"- **Reason:** {reason}")
                lines.append("")

        # Questions resolved
        resolved = changelog.get("questions_resolved", [])
        if resolved:
            lines.extend([
                "## Questions Resolved",
                ""
            ])
            for q in resolved:
                lines.append(f"- {q}")
            lines.append("")

        # New questions
        new_questions = changelog.get("new_questions", [])
        if new_questions:
            lines.extend([
                "## New Questions",
                ""
            ])
            for q in new_questions:
                lines.append(f"- {q}")
            lines.append("")

        return "\n".join(lines)

    def export_account(self, account_id: str, output_path: Union[str, Path]) -> Path:
        """
        Export all versions of an account to a single JSON file.

        Args:
            account_id: The account identifier
            output_path: Path for the export file

        Returns:
            Path to the exported file
        """
        output_path = Path(output_path)
        versions = self.list_versions(account_id)

        export_data = {
            "account_id": account_id,
            "exported_at": datetime.utcnow().isoformat(),
            "versions": {}
        }

        for version in versions:
            export_data["versions"][version] = {
                "account_memo": self.load_account_memo(account_id, version),
                "agent_spec": self.load_agent_spec(account_id, version),
                "changelog": self.load_changelog(account_id, version)
            }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        return output_path


def create_file_store(base_dir: Optional[str] = None) -> FileStore:
    """
    Factory function to create a FileStore.

    Args:
        base_dir: Optional base directory

    Returns:
        Configured FileStore instance
    """
    if base_dir:
        return FileStore(base_dir)
    return FileStore()


if __name__ == "__main__":
    # Test the file store
    store = FileStore("test_outputs/accounts")

    # Test saving
    test_memo = {
        "account_id": "test_company",
        "company_name": "Test Company",
        "version": "v1"
    }

    test_spec = {
        "agent_name": "Clara - Test Company",
        "version": "v1"
    }

    memo_path = store.save_account_memo("test_company", test_memo, "v1")
    spec_path = store.save_agent_spec("test_company", test_spec, "v1")

    print(f"Saved memo to: {memo_path}")
    print(f"Saved spec to: {spec_path}")

    # Test loading
    loaded_memo = store.load_account_memo("test_company", "v1")
    print(f"Loaded memo: {loaded_memo}")

    # Test listing
    accounts = store.list_accounts()
    print(f"Accounts: {accounts}")

    versions = store.list_versions("test_company")
    print(f"Versions: {versions}")

    # Cleanup
    store.delete_account("test_company")
    print("Test cleanup complete")
