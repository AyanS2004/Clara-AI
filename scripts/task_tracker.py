#!/usr/bin/env python3
"""
Task Tracker for Clara AI.
Creates tracking items for processed accounts using free alternatives.

Supports:
1. Local JSON file tracking (always available)
2. GitHub Issues (if configured)
3. Trello (if configured via TRELLO_API_KEY and TRELLO_TOKEN)
4. Mock HTTP endpoint (for testing/simulation)
5. Markdown task list (always available)

Environment Variables:
- GITHUB_TOKEN: GitHub personal access token
- GITHUB_REPO: GitHub repository (owner/repo format)
- TRELLO_API_KEY: Trello API key (get from https://trello.com/app-key)
- TRELLO_TOKEN: Trello token (generate from API key page)
- TRELLO_LIST_ID: Trello list ID to create cards in
- MOCK_WEBHOOK_URL: URL for mock HTTP endpoint (e.g., webhook.site)
"""

import json
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

try:
    import httpx
except ImportError:
    httpx = None


class LocalTaskTracker:
    """
    Local file-based task tracker.
    Always available, no external dependencies.
    """

    def __init__(self, tasks_file: str = "outputs/tasks.json"):
        self.tasks_file = Path(tasks_file)
        self.tasks_file.parent.mkdir(parents=True, exist_ok=True)
        self._load_tasks()

    def _load_tasks(self):
        """Load existing tasks from file."""
        if self.tasks_file.exists():
            with open(self.tasks_file, 'r') as f:
                self.tasks = json.load(f)
        else:
            self.tasks = {"tasks": [], "metadata": {"created": datetime.utcnow().isoformat()}}

    def _save_tasks(self):
        """Save tasks to file."""
        self.tasks["metadata"]["updated"] = datetime.utcnow().isoformat()
        with open(self.tasks_file, 'w') as f:
            json.dump(self.tasks, f, indent=2)

    def create_task(
        self,
        account_id: str,
        version: str,
        task_type: str,
        title: str,
        description: str,
        questions: List[str] = None
    ) -> Dict:
        """Create a new tracking task."""
        task = {
            "id": f"{account_id}_{version}_{len(self.tasks['tasks']) + 1}",
            "account_id": account_id,
            "version": version,
            "type": task_type,
            "title": title,
            "description": description,
            "questions": questions or [],
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }

        self.tasks["tasks"].append(task)
        self._save_tasks()
        return task

    def update_task_status(self, task_id: str, status: str) -> Optional[Dict]:
        """Update task status."""
        for task in self.tasks["tasks"]:
            if task["id"] == task_id:
                task["status"] = status
                task["updated_at"] = datetime.utcnow().isoformat()
                self._save_tasks()
                return task
        return None

    def get_tasks_for_account(self, account_id: str) -> List[Dict]:
        """Get all tasks for an account."""
        return [t for t in self.tasks["tasks"] if t["account_id"] == account_id]

    def get_pending_tasks(self) -> List[Dict]:
        """Get all pending tasks."""
        return [t for t in self.tasks["tasks"] if t["status"] == "pending"]

    def export_markdown(self, output_file: str = "outputs/TASKS.md") -> str:
        """Export tasks as Markdown checklist."""
        lines = [
            "# Clara AI - Task Tracker",
            f"*Last updated: {datetime.utcnow().isoformat()}*",
            "",
            "## Pending Tasks",
            ""
        ]

        pending = self.get_pending_tasks()
        if pending:
            for task in pending:
                status_marker = "[ ]"
                lines.append(f"- {status_marker} **{task['title']}** ({task['account_id']})")
                if task.get("questions"):
                    lines.append("  - Questions to resolve:")
                    for q in task["questions"]:
                        lines.append(f"    - {q}")
        else:
            lines.append("*No pending tasks*")

        lines.extend([
            "",
            "## Completed Tasks",
            ""
        ])

        completed = [t for t in self.tasks["tasks"] if t["status"] == "completed"]
        if completed:
            for task in completed:
                lines.append(f"- [x] **{task['title']}** ({task['account_id']})")
        else:
            lines.append("*No completed tasks*")

        lines.extend([
            "",
            "## All Accounts",
            ""
        ])

        accounts = set(t["account_id"] for t in self.tasks["tasks"])
        for account in sorted(accounts):
            account_tasks = self.get_tasks_for_account(account)
            v1_done = any(t["version"] == "v1" and t["status"] == "completed" for t in account_tasks)
            v2_done = any(t["version"] == "v2" and t["status"] == "completed" for t in account_tasks)

            status = "[DONE]" if v2_done else ("[V1 OK]" if v1_done else "[PENDING]")
            v1_mark = "[x]" if v1_done else "[ ]"
            v2_mark = "[x]" if v2_done else "[ ]"
            lines.append(f"- {status} **{account}**: V1 {v1_mark} | V2 {v2_mark}")

        content = "\n".join(lines)

        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)

        return content


class GitHubIssueTracker:
    """
    GitHub Issues-based task tracker.
    Requires GITHUB_TOKEN and GITHUB_REPO environment variables.
    """

    def __init__(self):
        self.token = os.environ.get("GITHUB_TOKEN")
        self.repo = os.environ.get("GITHUB_REPO")  # format: "owner/repo"
        self.available = bool(self.token and self.repo and httpx)

    def create_issue(
        self,
        account_id: str,
        version: str,
        task_type: str,
        title: str,
        body: str,
        labels: List[str] = None
    ) -> Optional[Dict]:
        """Create a GitHub issue for tracking."""
        if not self.available:
            return None

        url = f"https://api.github.com/repos/{self.repo}/issues"
        headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github.v3+json"
        }

        data = {
            "title": title,
            "body": body,
            "labels": labels or ["clara-ai", f"{version}", task_type]
        }

        try:
            response = httpx.post(url, json=data, headers=headers, timeout=30.0)
            if response.status_code == 201:
                return response.json()
        except Exception as e:
            print(f"Failed to create GitHub issue: {e}")

        return None


class TrelloTracker:
    """
    Trello-based task tracker.
    Requires TRELLO_API_KEY, TRELLO_TOKEN, and TRELLO_LIST_ID environment variables.

    Get your API key: https://trello.com/app-key
    Generate token: https://trello.com/1/authorize?expiration=never&scope=read,write&response_type=token&key=YOUR_API_KEY
    Get list ID: Use Trello API or add .json to any board URL
    """

    def __init__(self):
        self.api_key = os.environ.get("TRELLO_API_KEY")
        self.token = os.environ.get("TRELLO_TOKEN")
        self.list_id = os.environ.get("TRELLO_LIST_ID")
        self.available = bool(self.api_key and self.token and self.list_id and httpx)

        if self.available:
            logger.info("Trello integration enabled")

    def create_card(
        self,
        account_id: str,
        version: str,
        task_type: str,
        title: str,
        description: str,
        labels: List[str] = None
    ) -> Optional[Dict]:
        """Create a Trello card for tracking."""
        if not self.available:
            return None

        url = "https://api.trello.com/1/cards"
        params = {
            "key": self.api_key,
            "token": self.token,
            "idList": self.list_id,
            "name": title,
            "desc": description,
            "pos": "top"
        }

        try:
            response = httpx.post(url, params=params, timeout=30.0)
            if response.status_code == 200:
                card = response.json()
                logger.info(f"Created Trello card: {card.get('shortUrl')}")
                return card
            else:
                logger.warning(f"Trello API returned {response.status_code}: {response.text}")
        except Exception as e:
            logger.error(f"Failed to create Trello card: {e}")

        return None

    def get_card_url(self, card: Dict) -> Optional[str]:
        """Get the URL for a Trello card."""
        return card.get("shortUrl") if card else None


class MockWebhookTracker:
    """
    Mock HTTP endpoint tracker for testing and simulation.
    Sends task data to a configurable webhook URL (e.g., webhook.site, requestbin).

    Set MOCK_WEBHOOK_URL environment variable to enable.
    Useful for testing integrations or simulating Asana/other services.
    """

    def __init__(self):
        self.webhook_url = os.environ.get("MOCK_WEBHOOK_URL")
        self.available = bool(self.webhook_url and httpx)

        if self.available:
            logger.info(f"Mock webhook enabled: {self.webhook_url}")

    def send_task(
        self,
        account_id: str,
        version: str,
        task_type: str,
        title: str,
        description: str,
        metadata: Dict = None
    ) -> Optional[Dict]:
        """Send task data to the mock webhook endpoint."""
        if not self.available:
            return None

        payload = {
            "source": "clara-ai",
            "event_type": "task_created",
            "timestamp": datetime.utcnow().isoformat(),
            "task": {
                "account_id": account_id,
                "version": version,
                "task_type": task_type,
                "title": title,
                "description": description,
                "metadata": metadata or {}
            }
        }

        try:
            response = httpx.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10.0
            )
            logger.info(f"Sent to mock webhook: {response.status_code}")

            return {
                "status_code": response.status_code,
                "webhook_url": self.webhook_url,
                "payload": payload
            }
        except Exception as e:
            logger.error(f"Failed to send to mock webhook: {e}")

        return None


class AsanaMockTracker:
    """
    Simulated Asana tracker that logs what would be sent to Asana.
    This demonstrates the integration pattern without requiring Asana API access.

    In a real implementation, this would use:
    - ASANA_TOKEN environment variable
    - ASANA_PROJECT_ID environment variable
    - Asana REST API: https://developers.asana.com/docs/tasks
    """

    def __init__(self, log_file: str = "outputs/asana_mock.json"):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.available = True  # Always available as a mock
        self._load_log()

    def _load_log(self):
        """Load existing mock log."""
        if self.log_file.exists():
            with open(self.log_file, 'r') as f:
                self.log = json.load(f)
        else:
            self.log = {"tasks": [], "metadata": {"created": datetime.utcnow().isoformat()}}

    def _save_log(self):
        """Save mock log."""
        self.log["metadata"]["updated"] = datetime.utcnow().isoformat()
        with open(self.log_file, 'w') as f:
            json.dump(self.log, f, indent=2)

    def create_task(
        self,
        account_id: str,
        version: str,
        task_type: str,
        title: str,
        description: str,
        project_id: str = "mock_project_123"
    ) -> Dict:
        """
        Simulate creating an Asana task.

        In a real implementation, this would POST to:
        https://app.asana.com/api/1.0/tasks

        With payload:
        {
            "data": {
                "name": title,
                "notes": description,
                "projects": [project_id],
                "custom_fields": {...}
            }
        }
        """
        mock_task = {
            "gid": f"mock_{account_id}_{version}_{len(self.log['tasks']) + 1}",
            "name": title,
            "notes": description,
            "project_gid": project_id,
            "account_id": account_id,
            "version": version,
            "task_type": task_type,
            "created_at": datetime.utcnow().isoformat(),
            "permalink_url": f"https://app.asana.com/0/{project_id}/mock_task",
            "_mock": True,
            "_would_send": {
                "method": "POST",
                "url": "https://app.asana.com/api/1.0/tasks",
                "headers": {
                    "Authorization": "Bearer ASANA_TOKEN",
                    "Content-Type": "application/json"
                },
                "body": {
                    "data": {
                        "name": title,
                        "notes": description,
                        "projects": [project_id]
                    }
                }
            }
        }

        self.log["tasks"].append(mock_task)
        self._save_log()

        logger.info(f"[MOCK] Would create Asana task: {title}")
        return mock_task


class TaskTracker:
    """
    Unified task tracker that uses multiple backends.

    Backends (in order of preference):
    1. Local JSON (always enabled)
    2. GitHub Issues (if GITHUB_TOKEN and GITHUB_REPO set)
    3. Trello (if TRELLO_API_KEY, TRELLO_TOKEN, TRELLO_LIST_ID set)
    4. Mock webhook (if MOCK_WEBHOOK_URL set)
    5. Asana mock (always enabled for demonstration)
    6. Markdown export (always enabled)
    """

    def __init__(self, tasks_dir: str = "outputs"):
        self.local = LocalTaskTracker(f"{tasks_dir}/tasks.json")
        self.github = GitHubIssueTracker()
        self.trello = TrelloTracker()
        self.mock_webhook = MockWebhookTracker()
        self.asana_mock = AsanaMockTracker(f"{tasks_dir}/asana_mock.json")
        self.tasks_dir = tasks_dir

        # Log enabled integrations
        integrations = []
        if self.github.available:
            integrations.append("GitHub")
        if self.trello.available:
            integrations.append("Trello")
        if self.mock_webhook.available:
            integrations.append("MockWebhook")
        integrations.append("AsanaMock")  # Always available
        integrations.append("Local")  # Always available

        logger.info(f"Task tracker initialized with: {', '.join(integrations)}")

    def create_demo_task(
        self,
        account_id: str,
        questions: List[str] = None,
        output_files: Dict[str, str] = None
    ) -> Dict:
        """Create a task for demo processing (V1)."""
        title = f"Review Demo Config: {account_id}"

        description_parts = [
            f"## Demo Processing Complete",
            f"**Account ID:** {account_id}",
            f"**Version:** v1",
            "",
            "### Output Files"
        ]

        if output_files:
            for name, path in output_files.items():
                description_parts.append(f"- {name}: `{path}`")

        if questions:
            description_parts.extend([
                "",
                "### Questions/Unknowns to Resolve",
                ""
            ])
            for q in questions:
                description_parts.append(f"- [ ] {q}")

        description_parts.extend([
            "",
            "### Next Steps",
            "- [ ] Review extracted data accuracy",
            "- [ ] Verify emergency contacts",
            "- [ ] Check business hours",
            "- [ ] Schedule onboarding call"
        ])

        description = "\n".join(description_parts)

        # Create local task
        local_task = self.local.create_task(
            account_id=account_id,
            version="v1",
            task_type="demo-review",
            title=title,
            description=description,
            questions=questions
        )

        # Try to create GitHub issue
        github_issue = None
        if self.github.available:
            github_issue = self.github.create_issue(
                account_id=account_id,
                version="v1",
                task_type="demo-review",
                title=title,
                body=description,
                labels=["clara-ai", "v1", "demo-review"]
            )
            if github_issue:
                local_task["github_issue_url"] = github_issue.get("html_url")
                self.local._save_tasks()

        # Try to create Trello card
        if self.trello.available:
            trello_card = self.trello.create_card(
                account_id=account_id,
                version="v1",
                task_type="demo-review",
                title=title,
                description=description
            )
            if trello_card:
                local_task["trello_url"] = self.trello.get_card_url(trello_card)
                self.local._save_tasks()

        # Send to mock webhook if configured
        if self.mock_webhook.available:
            self.mock_webhook.send_task(
                account_id=account_id,
                version="v1",
                task_type="demo-review",
                title=title,
                description=description,
                metadata={"questions": questions, "output_files": output_files}
            )

        # Create Asana mock task (for demonstration)
        asana_task = self.asana_mock.create_task(
            account_id=account_id,
            version="v1",
            task_type="demo-review",
            title=title,
            description=description
        )
        local_task["asana_mock_gid"] = asana_task.get("gid")

        # Export markdown
        self.local.export_markdown(f"{self.tasks_dir}/TASKS.md")

        return local_task

    def create_onboarding_task(
        self,
        account_id: str,
        changes_count: int,
        questions_resolved: List[str] = None,
        new_questions: List[str] = None,
        output_files: Dict[str, str] = None
    ) -> Dict:
        """Create a task for onboarding processing (V2)."""
        title = f"V2 Ready for Review: {account_id}"

        description_parts = [
            f"## Onboarding Processing Complete",
            f"**Account ID:** {account_id}",
            f"**Version:** v2",
            f"**Changes Applied:** {changes_count}",
            "",
            "### Output Files"
        ]

        if output_files:
            for name, path in output_files.items():
                description_parts.append(f"- {name}: `{path}`")

        if questions_resolved:
            description_parts.extend([
                "",
                "### Questions Resolved ✓"
            ])
            for q in questions_resolved:
                description_parts.append(f"- ~~{q}~~")

        if new_questions:
            description_parts.extend([
                "",
                "### Remaining Questions"
            ])
            for q in new_questions:
                description_parts.append(f"- [ ] {q}")

        description_parts.extend([
            "",
            "### Next Steps",
            "- [ ] Review changelog for accuracy",
            "- [ ] Verify system prompt changes",
            "- [ ] Test agent in Retell",
            "- [ ] Deploy to production"
        ])

        description = "\n".join(description_parts)

        # Mark v1 task as completed
        v1_tasks = [t for t in self.local.get_tasks_for_account(account_id) if t["version"] == "v1"]
        for t in v1_tasks:
            self.local.update_task_status(t["id"], "completed")

        # Create local task
        local_task = self.local.create_task(
            account_id=account_id,
            version="v2",
            task_type="v2-review",
            title=title,
            description=description,
            questions=new_questions
        )

        # Try to create GitHub issue
        if self.github.available:
            github_issue = self.github.create_issue(
                account_id=account_id,
                version="v2",
                task_type="v2-review",
                title=title,
                body=description,
                labels=["clara-ai", "v2", "v2-review"]
            )
            if github_issue:
                local_task["github_issue_url"] = github_issue.get("html_url")
                self.local._save_tasks()

        # Try to create Trello card
        if self.trello.available:
            trello_card = self.trello.create_card(
                account_id=account_id,
                version="v2",
                task_type="v2-review",
                title=title,
                description=description
            )
            if trello_card:
                local_task["trello_url"] = self.trello.get_card_url(trello_card)
                self.local._save_tasks()

        # Send to mock webhook if configured
        if self.mock_webhook.available:
            self.mock_webhook.send_task(
                account_id=account_id,
                version="v2",
                task_type="v2-review",
                title=title,
                description=description,
                metadata={
                    "changes_count": changes_count,
                    "questions_resolved": questions_resolved,
                    "new_questions": new_questions,
                    "output_files": output_files
                }
            )

        # Create Asana mock task (for demonstration)
        asana_task = self.asana_mock.create_task(
            account_id=account_id,
            version="v2",
            task_type="v2-review",
            title=title,
            description=description
        )
        local_task["asana_mock_gid"] = asana_task.get("gid")

        # Export markdown
        self.local.export_markdown(f"{self.tasks_dir}/TASKS.md")

        return local_task

    def get_summary(self) -> Dict:
        """Get a summary of all tasks."""
        all_tasks = self.local.tasks["tasks"]

        return {
            "total": len(all_tasks),
            "pending": len([t for t in all_tasks if t["status"] == "pending"]),
            "completed": len([t for t in all_tasks if t["status"] == "completed"]),
            "accounts": len(set(t["account_id"] for t in all_tasks)),
            "integrations": {
                "github_enabled": self.github.available,
                "trello_enabled": self.trello.available,
                "mock_webhook_enabled": self.mock_webhook.available,
                "asana_mock_enabled": self.asana_mock.available
            }
        }


# Singleton instance for easy import
_tracker = None

def get_tracker(tasks_dir: str = "outputs") -> TaskTracker:
    """Get or create the task tracker instance."""
    global _tracker
    if _tracker is None:
        _tracker = TaskTracker(tasks_dir)
    return _tracker


if __name__ == "__main__":
    # Test the tracker
    tracker = get_tracker()

    # Create demo task
    demo_task = tracker.create_demo_task(
        account_id="test_company",
        questions=["Timezone not specified", "Emergency contacts incomplete"],
        output_files={
            "account_memo": "outputs/accounts/test_company/v1/account_memo.json",
            "agent_spec": "outputs/accounts/test_company/v1/agent_spec.json"
        }
    )
    print(f"Created demo task: {demo_task['id']}")

    # Create onboarding task
    onboarding_task = tracker.create_onboarding_task(
        account_id="test_company",
        changes_count=5,
        questions_resolved=["Timezone not specified"],
        new_questions=["Coverage area boundaries unclear"],
        output_files={
            "account_memo": "outputs/accounts/test_company/v2/account_memo.json",
            "agent_spec": "outputs/accounts/test_company/v2/agent_spec.json",
            "changelog": "outputs/accounts/test_company/v2/changelog.md"
        }
    )
    print(f"Created onboarding task: {onboarding_task['id']}")

    # Print summary
    summary = tracker.get_summary()
    print(f"\nSummary: {summary}")

    # Print markdown
    print("\n" + "="*50)
    print(open("outputs/TASKS.md").read())
