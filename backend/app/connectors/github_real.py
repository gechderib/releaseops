from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import GitHubConnector
from app.errors import IntegrationUnavailableError

settings = get_settings()


def _raise_for_status(resp: httpx.Response) -> None:
    """Converts any non-2xx response into IntegrationUnavailableError, so a
    failed GitHub call always surfaces as a recoverable error (SRS Section 18)
    -- it marks the calling action/step failed with a clear reason -- instead
    of an uncaught httpx.HTTPStatusError crashing the request."""
    try:
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise IntegrationUnavailableError(
            f"GitHub API returned {resp.status_code} for {resp.request.method} {resp.request.url}: "
            f"{resp.text[:300]}"
        ) from exc


class RealGitHubConnector(GitHubConnector):
    def __init__(self) -> None:
        self._client = httpx.Client(
            base_url=settings.github_api_base_url,
            headers={
                "Authorization": f"Bearer {settings.github_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=15.0,
            # GitHub's job-logs endpoint responds with a 302 to a time-limited
            # blob-storage URL; without this the log body is just empty.
            follow_redirects=True,
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            return self._client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise IntegrationUnavailableError(f"GitHub API timed out: {method} {path}") from exc
        except httpx.HTTPError as exc:
            raise IntegrationUnavailableError(f"GitHub API request failed: {method} {path}: {exc}") from exc

    def _get(self, path: str) -> httpx.Response:
        response = self._request("GET", path)
        if response.status_code == 429 or response.status_code >= 500:
            raise IntegrationUnavailableError(
                f"GitHub API rate-limited/unavailable ({response.status_code}): {path}"
            )
        return response

    def get_workflow_run(self, repo_external_id: str, run_id: str) -> dict[str, Any]:
        resp = self._get(f"/repos/{repo_external_id}/actions/runs/{run_id}")
        _raise_for_status(resp)
        return resp.json()

    def get_workflow_logs(self, repo_external_id: str, run_id: str) -> str:
        jobs_resp = self._get(f"/repos/{repo_external_id}/actions/runs/{run_id}/jobs")
        _raise_for_status(jobs_resp)
        jobs = jobs_resp.json().get("jobs", [])
        failed_job_ids = [j["id"] for j in jobs if j.get("conclusion") == "failure"] or [
            j["id"] for j in jobs
        ]
        chunks: list[str] = []
        for job_id in failed_job_ids:
            log_resp = self._get(f"/repos/{repo_external_id}/actions/jobs/{job_id}/logs")
            if log_resp.status_code == 200:
                chunks.append(log_resp.text)
        return "\n".join(chunks)

    def get_commit(self, repo_external_id: str, sha: str) -> dict[str, Any]:
        resp = self._get(f"/repos/{repo_external_id}/commits/{sha}")
        _raise_for_status(resp)
        return resp.json()

    def get_pull_request(self, repo_external_id: str, number: int) -> dict[str, Any] | None:
        resp = self._get(f"/repos/{repo_external_id}/pulls/{number}")
        if resp.status_code == 404:
            return None
        _raise_for_status(resp)
        return resp.json()

    def get_changed_files(self, repo_external_id: str, sha: str) -> list[dict[str, Any]]:
        resp = self._get(f"/repos/{repo_external_id}/commits/{sha}")
        _raise_for_status(resp)
        return resp.json().get("files", [])

    def create_issue(self, repo_external_id: str, title: str, body: str) -> dict[str, Any]:
        resp = self._request(
            "POST", f"/repos/{repo_external_id}/issues", json={"title": title, "body": body}
        )
        if resp.status_code >= 500 or resp.status_code == 429:
            raise IntegrationUnavailableError(f"GitHub create_issue unavailable ({resp.status_code})")
        _raise_for_status(resp)
        return resp.json()

    def rerun_workflow(self, repo_external_id: str, run_id: str) -> dict[str, Any]:
        resp = self._request("POST", f"/repos/{repo_external_id}/actions/runs/{run_id}/rerun-failed-jobs")
        if resp.status_code >= 500 or resp.status_code == 429:
            raise IntegrationUnavailableError(f"GitHub rerun_workflow unavailable ({resp.status_code})")
        _raise_for_status(resp)
        return {"run_id": run_id, "status": "queued"}
