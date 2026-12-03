import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models.action import ActionStatus, ProposedAction
from app.models.incident import Incident
from app.models.user import User
from app.policy.engine import approve_action, reject_action
from app.schemas.action import ActionDecisionRequest, ProposedActionOut

router = APIRouter(prefix="/api/v1/actions", tags=["actions"])


@router.get("", response_model=list[ProposedActionOut])
def list_actions(
    status_filter: ActionStatus | None = Query(default=None, alias="status"),
    incident_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProposedActionOut]:
    query = (
        db.query(ProposedAction)
        .join(Incident, ProposedAction.incident_id == Incident.id)
        .filter(Incident.workspace_id == user.workspace_id)
    )
    if status_filter:
        query = query.filter(ProposedAction.status == status_filter)
    if incident_id:
        query = query.filter(ProposedAction.incident_id == incident_id)
    actions = query.order_by(ProposedAction.created_at.desc()).all()
    return [ProposedActionOut.model_validate(a) for a in actions]


@router.post("/{action_id}/approve", response_model=ProposedActionOut)
def approve(
    action_id: uuid.UUID,
    request: ActionDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProposedActionOut:
    action = approve_action(db, action_id=action_id, user=user, comment=request.comment)
    return ProposedActionOut.model_validate(action)


@router.post("/{action_id}/reject", response_model=ProposedActionOut)
def reject(
    action_id: uuid.UUID,
    request: ActionDecisionRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProposedActionOut:
    action = reject_action(db, action_id=action_id, user=user, comment=request.comment)
    return ProposedActionOut.model_validate(action)
