import uuid

from app.agents.graph import run_investigation
from app.agents.state import InvestigationState
from app.connectors.github_mock import MockGitHubConnector
from app.schemas.agent_outputs import IncidentReport


def _build_state(run_id: str) -> InvestigationState:
    connector = MockGitHubConnector()
    repo_external_id = "demo-org/demo-service"
    run = connector.get_workflow_run(repo_external_id, run_id)
    logs = connector.get_workflow_logs(repo_external_id, run_id)
    commit = connector.get_commit(repo_external_id, run["head_sha"])
    changed_files = connector.get_changed_files(repo_external_id, run["head_sha"])
    return InvestigationState(
        incident_id=str(uuid.uuid4()),
        investigation_run_id=str(uuid.uuid4()),
        workspace_id=str(uuid.uuid4()),
        repository_id=str(uuid.uuid4()),
        repo_external_id=repo_external_id,
        run_id=run_id,
        logs=logs,
        commit_sha=commit["sha"],
        commit_message=commit["commit"]["message"],
        changed_files=changed_files,
        ci_status="failure",
        recent_failure_rate=0.1,
    )


def test_full_graph_produces_valid_incident_report(db):
    state = _build_state("424242")
    result = run_investigation(db, state)

    assert all(status == "completed" for status in result.step_status.values())
    assert result.synthesis_report is not None
    # Round-trips through the exact SRS Section 8 structured-output contract.
    report = IncidentReport.model_validate(result.synthesis_report)
    assert report.failure_category != ""
    assert len(report.probable_causes) > 0
    assert len(report.recommended_actions) > 0

    assert result.action_plan is not None
    assert len(result.action_plan["proposed_actions"]) > 0
    assert result.notification_payload is not None
    assert result.notification_payload["telegram_text"]


def test_coordinator_failure_short_circuits_the_graph(db):
    state = InvestigationState(
        incident_id=str(uuid.uuid4()),
        investigation_run_id=str(uuid.uuid4()),
        workspace_id=str(uuid.uuid4()),
        repository_id=str(uuid.uuid4()),
        repo_external_id="demo-org/demo-service",
        run_id="no-logs",
        logs="",
    )
    result = run_investigation(db, state)

    assert result.step_status == {"coordinator": "failed"}
    assert result.synthesis_report is None
    assert result.action_plan is None
