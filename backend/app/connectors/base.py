from abc import ABC, abstractmethod
from typing import Any


class GitHubConnector(ABC):
    """GitHub evidence collection + mutation surface (FR-02/04/13).

    Every method raises app.errors.IntegrationUnavailableError on rate-limit,
    timeout, or outage so callers can surface a recoverable error (SRS Section 18)
    rather than crash or silently report success.
    """

    @abstractmethod
    def get_workflow_run(self, repo_external_id: str, run_id: str) -> dict[str, Any]: ...

    @abstractmethod
    def get_workflow_logs(self, repo_external_id: str, run_id: str) -> str: ...

    @abstractmethod
    def get_commit(self, repo_external_id: str, sha: str) -> dict[str, Any]: ...

    @abstractmethod
    def get_pull_request(self, repo_external_id: str, number: int) -> dict[str, Any] | None: ...

    @abstractmethod
    def get_changed_files(self, repo_external_id: str, sha: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def create_issue(self, repo_external_id: str, title: str, body: str) -> dict[str, Any]: ...

    @abstractmethod
    def rerun_workflow(self, repo_external_id: str, run_id: str) -> dict[str, Any]: ...


class TelegramNotifier(ABC):
    @abstractmethod
    def send_message(self, chat_id: str, text: str) -> dict[str, Any]: ...
