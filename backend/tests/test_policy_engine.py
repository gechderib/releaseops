from datetime import UTC, datetime

import pytest

import app.policy.engine as policy_engine
from app.errors import ConflictError, ForbiddenError
from app.models.action import ActionStatus, ProposedAction
from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.models.repository import Repository
from app.models.risk import RiskLevel
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.policy.engine import approve_action, reject_action
from app.security import hash_password


class _FakeGitHubConnector:
    """Test double standing in for the real network call -- this policy-engine
    unit test is about the approval/role/eligibility logic, not about
    exercising a real GitHub call (that's covered by manual/real-mode testing
    against an actual repo, since this build has no mock connector)."""

    def create_issue(self, repo_external_id, title, body):
        return {"number": 1, "html_url": f"https://github.com/{repo_external_id}/issues/1"}

    def rerun_workflow(self, repo_external_id, run_id):
        return {"run_id": run_id, "status": "queued"}


@pytest.fixture(autouse=True)
def _fake_github_connector(monkeypatch):
    monkeypatch.setattr(policy_engine, "get_github_connector", lambda: _FakeGitHubConnector())


def _make_incident_with_action(db, *, action_type="github_create_issue", repo_enabled=True):
    workspace = Workspace(name="Test Workspace", settings={})
    db.add(workspace)
    db.flush()

    repo = Repository(
        workspace_id=workspace.id,
        provider="github",
        external_repo_id="test-org/test-repo",
        name="test-org/test-repo",
        enabled=repo_enabled,
    )
    db.add(repo)
    db.flush()

    incident = Incident(
        workspace_id=workspace.id,
        repository_id=repo.id,
        external_run_id="1",
        title="Test incident",
        status=IncidentStatus.AWAITING_APPROVAL,
        severity=IncidentSeverity.MEDIUM,
        first_seen_at=datetime.now(UTC),
    )
    db.add(incident)
    db.flush()

    params = (
        {"repo_external_id": "test-org/test-repo", "title": "t", "body": "b"}
        if action_type == "github_create_issue"
        else {"repo_external_id": "test-org/test-repo", "run_id": "1"}
    )
    action = ProposedAction(
        incident_id=incident.id,
        action_type=action_type,
        parameters_json=params,
        risk_level=RiskLevel.LOW,
    )
    db.add(action)

    user = User(
        workspace_id=workspace.id,
        email=f"sre-{incident.id}@test.demo",
        hashed_password=hash_password("pw"),
        role=UserRole.DEVOPS_SRE,
    )
    dev = User(
        workspace_id=workspace.id,
        email=f"dev-{incident.id}@test.demo",
        hashed_password=hash_password("pw"),
        role=UserRole.DEVELOPER,
    )
    db.add_all([user, dev])
    db.flush()
    return action, user, dev


def test_developer_cannot_approve_create_issue(db):
    action, _sre, dev = _make_incident_with_action(db)
    with pytest.raises(ForbiddenError):
        approve_action(db, action_id=action.id, user=dev, comment=None)


def test_sre_can_approve_and_action_executes(db):
    action, sre, _dev = _make_incident_with_action(db)
    result = approve_action(db, action_id=action.id, user=sre, comment="ok")
    assert result.status == ActionStatus.EXECUTED
    assert len(result.executions) == 1


def test_approval_is_not_reusable_once_decided(db):
    action, sre, _dev = _make_incident_with_action(db)
    approve_action(db, action_id=action.id, user=sre, comment=None)
    with pytest.raises(ConflictError):
        approve_action(db, action_id=action.id, user=sre, comment=None)


def test_reject_records_decision_without_executing(db):
    action, sre, _dev = _make_incident_with_action(db)
    result = reject_action(db, action_id=action.id, user=sre, comment="not now")
    assert result.status == ActionStatus.REJECTED
    assert result.executions == []


def test_disabled_repository_fails_eligibility_at_approval_time(db):
    action, sre, _dev = _make_incident_with_action(db, repo_enabled=False)
    result = approve_action(db, action_id=action.id, user=sre, comment=None)
    assert result.status == ActionStatus.FAILED
    assert len(result.executions) == 1
    assert "error" in result.executions[0].result
