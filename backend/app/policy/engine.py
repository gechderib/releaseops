import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.connectors.base import GitHubConnector
from app.connectors.factory import get_github_connector
from app.errors import (
    ConflictError,
    ForbiddenError,
    IntegrationUnavailableError,
    NotFoundError,
)
from app.models.action import (
    ActionExecution,
    ActionStatus,
    Approval,
    ApprovalDecision,
    ProposedAction,
)
from app.models.incident import Incident
from app.models.user import User
from app.policy.allowlist import (
    ALLOWLISTED_ACTIONS,
    CreateIssueParams,
    RerunWorkflowParams,
)
from app.services import audit_service
from app.services.notification_service import notify_workspace


def _execute_create_issue(connector: GitHubConnector, params: CreateIssueParams) -> dict:
    result = connector.create_issue(params.repo_external_id, params.title, params.body)
    return {"provider_operation_id": str(result.get("number")), "result": result}


def _execute_rerun_workflow(connector: GitHubConnector, params: RerunWorkflowParams) -> dict:
    result = connector.rerun_workflow(params.repo_external_id, params.run_id)
    return {"provider_operation_id": str(result.get("run_id")), "result": result}


_EXECUTORS: dict[str, tuple[type[BaseModel], callable]] = {
    "github_create_issue": (CreateIssueParams, _execute_create_issue),
    "github_rerun_workflow": (RerunWorkflowParams, _execute_rerun_workflow),
}


def _get_action_or_404(db: Session, action_id: uuid.UUID) -> ProposedAction:
    action = db.get(ProposedAction, action_id)
    if action is None:
        raise NotFoundError("Proposed action not found")
    return action


def _require_proposed(action: ProposedAction) -> None:
    if action.status != ActionStatus.PROPOSED:
        raise ConflictError(
            f"Action is '{action.status.value}', not 'proposed' -- it has already been decided "
            "and this approval cannot be reused for a different decision."
        )


def _require_role(action: ProposedAction, user: User) -> None:
    policy = ALLOWLISTED_ACTIONS.get(action.action_type)
    if policy is None:
        raise ConflictError(f"Action type '{action.action_type}' is not allowlisted")
    if user.role.value not in policy.required_roles:
        raise ForbiddenError(f"Role '{user.role.value}' cannot approve '{action.action_type}'")


def reject_action(db: Session, *, action_id: uuid.UUID, user: User, comment: str | None) -> ProposedAction:
    action = _get_action_or_404(db, action_id)
    _require_proposed(action)
    _require_role(action, user)

    db.add(
        Approval(
            proposed_action_id=action.id,
            user_id=user.id,
            decision=ApprovalDecision.REJECTED,
            comment=comment,
            decided_at=datetime.now(UTC),
        )
    )
    action.status = ActionStatus.REJECTED
    audit_service.record_event(
        db,
        workspace_id=None,
        actor_type="user",
        actor_id=str(user.id),
        event_type="action.rejected",
        target_reference=str(action.id),
        metadata={"action_type": action.action_type, "comment": comment},
    )
    db.commit()
    db.refresh(action)
    return action


def approve_action(db: Session, *, action_id: uuid.UUID, user: User, comment: str | None) -> ProposedAction:
    action = _get_action_or_404(db, action_id)
    _require_proposed(action)
    _require_role(action, user)

    db.add(
        Approval(
            proposed_action_id=action.id,
            user_id=user.id,
            decision=ApprovalDecision.APPROVED,
            comment=comment,
            decided_at=datetime.now(UTC),
        )
    )
    action.status = ActionStatus.APPROVED
    db.flush()

    incident = db.get(Incident, action.incident_id)
    policy = ALLOWLISTED_ACTIONS[action.action_type]
    param_schema, executor = _EXECUTORS[action.action_type]

    # Re-validate parameters and eligibility fresh, right before execution --
    # an approval is not reusable for a different/stale payload (SRS Section 17/18).
    try:
        params = param_schema.model_validate(action.parameters_json)
        if not policy.eligibility_check(db, action):
            raise ConflictError("Action is no longer eligible for execution")
    except (ValidationError, ConflictError) as exc:
        action.status = ActionStatus.FAILED
        db.add(
            ActionExecution(
                proposed_action_id=action.id,
                provider_operation_id=None,
                result={"error": str(exc)},
                executed_at=datetime.now(UTC),
            )
        )
        audit_service.record_event(
            db,
            workspace_id=incident.workspace_id if incident else None,
            actor_type="system",
            actor_id=None,
            event_type="action.execution_failed",
            target_reference=str(action.id),
            metadata={"reason": str(exc)},
        )
        db.commit()
        if incident:
            notify_workspace(db, incident, f"⚠️ Action {action.action_type} failed re-validation: {exc}")
        db.refresh(action)
        return action

    connector = get_github_connector()
    try:
        outcome = executor(connector, params)
    except IntegrationUnavailableError as exc:
        action.status = ActionStatus.FAILED
        db.add(
            ActionExecution(
                proposed_action_id=action.id,
                provider_operation_id=None,
                result={"error": str(exc)},
                executed_at=datetime.now(UTC),
            )
        )
        audit_service.record_event(
            db,
            workspace_id=incident.workspace_id if incident else None,
            actor_type="system",
            actor_id=None,
            event_type="action.execution_failed",
            target_reference=str(action.id),
            metadata={"reason": str(exc)},
        )
        db.commit()
        if incident:
            notify_workspace(db, incident, f"⚠️ Action {action.action_type} failed: provider unavailable.")
        db.refresh(action)
        return action

    action.status = ActionStatus.EXECUTED
    db.add(
        ActionExecution(
            proposed_action_id=action.id,
            provider_operation_id=outcome["provider_operation_id"],
            result=outcome["result"],
            executed_at=datetime.now(UTC),
        )
    )
    audit_service.record_event(
        db,
        workspace_id=incident.workspace_id if incident else None,
        actor_type="user",
        actor_id=str(user.id),
        event_type="action.executed",
        target_reference=str(action.id),
        metadata={"action_type": action.action_type, "outcome": outcome["result"]},
    )
    db.commit()
    if incident:
        notify_workspace(db, incident, f"✅ Action {action.action_type} approved and executed.")
    db.refresh(action)
    return action
