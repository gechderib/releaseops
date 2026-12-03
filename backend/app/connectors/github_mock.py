"""Deterministic-but-varied mock GitHub connector.

Same (repo, run_id) always reproduces the same fixture -- needed so webhook
dedup/idempotency behaves sensibly across retries/demo re-runs. Different
(repo, run_id) pairs vary across a small table of realistic failure
scenarios, so a demo walking through several incidents looks plausible
rather than showing the same canned output every time.
"""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from app.connectors.base import GitHubConnector

SCENARIOS: list[dict[str, Any]] = [
    {
        "key": "test_failure",
        "failure_category": "test_failure",
        "log": (
            "Run pytest tests/\n"
            "=========================== FAILURES ===========================\n"
            "___________________ test_checkout_calculates_total ___________________\n"
            "    def test_checkout_calculates_total():\n"
            ">       assert total == Decimal('42.00')\n"
            "E       AssertionError: assert Decimal('41.50') == Decimal('42.00')\n"
            "tests/test_checkout.py:88: AssertionError\n"
            "=========================== 1 failed, 142 passed in 38.21s ==========\n"
            "Error: Process completed with exit code 1.\n"
        ),
        "changed_files": [
            {"filename": "app/pricing/discounts.py", "status": "modified", "additions": 18, "deletions": 4},
            {"filename": "tests/test_checkout.py", "status": "modified", "additions": 3, "deletions": 0},
        ],
        "commit_message": "Adjust bulk discount rounding for checkout totals",
    },
    {
        "key": "build_failure",
        "failure_category": "build_failure",
        "log": (
            "Run npm run build\n"
            "src/components/InvoiceTable.tsx:42:11 - error TS2339: "
            "Property 'currencyCode' does not exist on type 'Invoice'.\n"
            "42   invoice.currencyCode\n"
            "               ~~~~~~~~~~~~\n"
            "Found 1 error in src/components/InvoiceTable.tsx:42\n"
            "Error: Process completed with exit code 2.\n"
        ),
        "changed_files": [
            {"filename": "src/types/invoice.ts", "status": "modified", "additions": 2, "deletions": 1},
            {"filename": "src/components/InvoiceTable.tsx", "status": "modified", "additions": 6, "deletions": 1},
        ],
        "commit_message": "Show currency code on invoice table rows",
    },
    {
        "key": "timeout",
        "failure_category": "timeout",
        "log": (
            "Run ./scripts/integration-tests.sh\n"
            "Waiting for service 'payments-api' to become healthy...\n"
            "Waiting for service 'payments-api' to become healthy...\n"
            "Error: Timed out waiting for 'payments-api' after 300s\n"
            "Error: Process completed with exit code 124.\n"
        ),
        "changed_files": [
            {"filename": "docker-compose.ci.yml", "status": "modified", "additions": 5, "deletions": 5},
            {"filename": "services/payments/Dockerfile", "status": "modified", "additions": 1, "deletions": 1},
        ],
        "commit_message": "Bump payments-api base image and healthcheck interval",
    },
    {
        "key": "dependency_resolution_failure",
        "failure_category": "dependency_resolution_failure",
        "log": (
            "Run pip install -r requirements.txt\n"
            "ERROR: Cannot install package-a==2.3.0 and package-b==1.0.4 because "
            "these package versions have conflicting dependencies.\n"
            "The conflict is caused by:\n"
            "    package-a 2.3.0 depends on httpx>=0.27\n"
            "    package-b 1.0.4 depends on httpx<0.26\n"
            "Error: Process completed with exit code 1.\n"
        ),
        "changed_files": [
            {"filename": "requirements.txt", "status": "modified", "additions": 2, "deletions": 2},
        ],
        "commit_message": "Bump package-a to 2.3.0 for the new webhook retry API",
    },
    {
        "key": "flaky_test",
        "failure_category": "flaky_test",
        "log": (
            "Run pytest tests/ -k integration\n"
            "tests/test_notifications.py::test_telegram_retry_backoff FAILED\n"
            "    def test_telegram_retry_backoff():\n"
            ">       assert mock_sleep.call_count == 3\n"
            "E       AssertionError: assert 2 == 3\n"
            "(This test has failed intermittently in 4 of the last 20 runs.)\n"
            "=========================== 1 failed, 201 passed in 51.04s ==========\n"
        ),
        "changed_files": [
            {"filename": "app/notifications/retry.py", "status": "modified", "additions": 9, "deletions": 2},
        ],
        "commit_message": "Tune retry backoff jitter for notification delivery",
    },
]


def _pick_scenario(repo_external_id: str, run_id: str) -> dict[str, Any]:
    digest = hashlib.sha256(f"{repo_external_id}:{run_id}".encode()).hexdigest()
    index = int(digest, 16) % len(SCENARIOS)
    return SCENARIOS[index]


def _deterministic_sha(repo_external_id: str, run_id: str) -> str:
    return hashlib.sha256(f"{repo_external_id}:{run_id}:commit".encode()).hexdigest()[:40]


class MockGitHubConnector(GitHubConnector):
    def get_workflow_run(self, repo_external_id: str, run_id: str) -> dict[str, Any]:
        scenario = _pick_scenario(repo_external_id, run_id)
        started = datetime.now(UTC) - timedelta(minutes=5)
        return {
            "id": run_id,
            "name": "CI",
            "status": "completed",
            "conclusion": "failure",
            "head_sha": _deterministic_sha(repo_external_id, run_id),
            "head_branch": "main",
            "run_started_at": started.isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
            "html_url": f"https://github.com/{repo_external_id}/actions/runs/{run_id}",
            "_scenario": scenario["key"],
        }

    def get_workflow_logs(self, repo_external_id: str, run_id: str) -> str:
        return _pick_scenario(repo_external_id, run_id)["log"]

    def get_commit(self, repo_external_id: str, sha: str) -> dict[str, Any]:
        scenario = _pick_scenario(repo_external_id, sha)
        return {
            "sha": sha,
            "commit": {
                "message": scenario["commit_message"],
                "author": {"name": "demo-engineer", "date": datetime.now(UTC).isoformat()},
            },
            "html_url": f"https://github.com/{repo_external_id}/commit/{sha}",
        }

    def get_pull_request(self, repo_external_id: str, number: int) -> dict[str, Any] | None:
        scenario = _pick_scenario(repo_external_id, str(number))
        return {
            "number": number,
            "title": scenario["commit_message"],
            "state": "open",
            "additions": sum(f["additions"] for f in scenario["changed_files"]),
            "deletions": sum(f["deletions"] for f in scenario["changed_files"]),
            "changed_files": len(scenario["changed_files"]),
            "html_url": f"https://github.com/{repo_external_id}/pull/{number}",
        }

    def get_changed_files(self, repo_external_id: str, sha: str) -> list[dict[str, Any]]:
        return _pick_scenario(repo_external_id, sha)["changed_files"]

    def create_issue(self, repo_external_id: str, title: str, body: str) -> dict[str, Any]:
        issue_number = int(hashlib.sha256(f"{repo_external_id}:{title}".encode()).hexdigest()[:6], 16) % 9000 + 100
        return {
            "number": issue_number,
            "title": title,
            "html_url": f"https://github.com/{repo_external_id}/issues/{issue_number}",
            "state": "open",
        }

    def rerun_workflow(self, repo_external_id: str, run_id: str) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "status": "queued",
            "html_url": f"https://github.com/{repo_external_id}/actions/runs/{run_id}",
        }
