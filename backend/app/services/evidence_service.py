import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.connectors.base import GitHubConnector
from app.models.incident import Incident

MIN_SAMPLE_SIZE = 3
LOOKBACK_DAYS = 30


def collect_evidence(connector: GitHubConnector, *, repo_external_id: str, run_id: str) -> dict:
    """Gathers everything the investigation graph needs for one workflow run
    (FR-04): workflow/job metadata, logs, commit metadata, changed files, PR
    context. Returns a flat dict matching app.agents.state.InvestigationState's
    evidence fields."""
    run = connector.get_workflow_run(repo_external_id, run_id)
    logs = connector.get_workflow_logs(repo_external_id, run_id)
    commit_sha = run.get("head_sha", "")
    commit = connector.get_commit(repo_external_id, commit_sha) if commit_sha else {}
    changed_files = connector.get_changed_files(repo_external_id, commit_sha) if commit_sha else []

    return {
        "workflow_name": run.get("name", "CI"),
        "logs": logs,
        "commit_sha": commit_sha,
        "commit_message": commit.get("commit", {}).get("message", ""),
        "changed_files": changed_files,
        "ci_status": run.get("conclusion") or run.get("status"),
        "run": run,
        "commit": commit,
    }


def recent_failure_rate(db: Session, repository_id: uuid.UUID) -> float | None:
    """Recent-history signal for the risk engine (SRS Section 9): fraction of
    this repository's incidents in the last LOOKBACK_DAYS. Returns None (an
    explicit 'missing input', not a guess) when there isn't enough history yet
    to be meaningful -- e.g. a freshly connected repository."""
    since = datetime.now(UTC) - timedelta(days=LOOKBACK_DAYS)
    total = (
        db.query(Incident)
        .filter(Incident.repository_id == repository_id, Incident.created_at >= since)
        .count()
    )
    if total < MIN_SAMPLE_SIZE:
        return None
    # Every ingested row here is itself an incident (a CI failure), so this is
    # the failure density relative to an assumed baseline cadence rather than a
    # true pass/fail ratio -- a reasonable scaffold proxy without run-history
    # data for successful runs, which this MVP does not ingest.
    return min(1.0, total / (MIN_SAMPLE_SIZE * 4))
