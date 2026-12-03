import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, pagination_params
from app.errors import ConflictError, NotFoundError
from app.models.action import ProposedAction
from app.models.incident import Incident, IncidentSeverity, IncidentStatus
from app.models.repository import Repository
from app.models.user import User
from app.schemas.incident import (
    IncidentDetailOut,
    IncidentFeedbackRequest,
    IncidentListOut,
    IncidentOut,
    IncidentTimelineOut,
    TimelineEntry,
)
from app.schemas.investigation import InvestigateRequest, InvestigationRunOut
from app.services.investigation_service import investigate_workflow_failure

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


@router.get("", response_model=IncidentListOut)
def list_incidents(
    status_filter: IncidentStatus | None = Query(default=None, alias="status"),
    severity: IncidentSeverity | None = Query(default=None),
    repository_id: uuid.UUID | None = Query(default=None),
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> IncidentListOut:
    pagination = pagination_params(page, page_size)
    query = db.query(Incident).filter(Incident.workspace_id == user.workspace_id)
    if status_filter:
        query = query.filter(Incident.status == status_filter)
    if severity:
        query = query.filter(Incident.severity == severity)
    if repository_id:
        query = query.filter(Incident.repository_id == repository_id)

    total = query.count()
    items = (
        query.order_by(Incident.created_at.desc())
        .offset(pagination["offset"])
        .limit(pagination["limit"])
        .all()
    )
    return IncidentListOut(items=[IncidentOut.model_validate(i) for i in items], total=total)


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident(
    incident_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> IncidentDetailOut:
    incident = db.get(Incident, incident_id)
    if incident is None or incident.workspace_id != user.workspace_id:
        raise NotFoundError("Incident not found")
    latest_run = incident.investigation_runs[-1] if incident.investigation_runs else None
    out = IncidentDetailOut.model_validate(incident)
    out.report = latest_run.report_json if latest_run else None
    return out


@router.get("/{incident_id}/timeline", response_model=IncidentTimelineOut)
def get_incident_timeline(
    incident_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> IncidentTimelineOut:
    incident = db.get(Incident, incident_id)
    if incident is None or incident.workspace_id != user.workspace_id:
        raise NotFoundError("Incident not found")

    entries: list[TimelineEntry] = [
        TimelineEntry(timestamp=incident.first_seen_at, event_type="incident.opened", description=incident.title)
    ]
    for run in incident.investigation_runs:
        if run.started_at:
            entries.append(
                TimelineEntry(timestamp=run.started_at, event_type="investigation.started", description=str(run.id))
            )
        if run.completed_at:
            entries.append(
                TimelineEntry(
                    timestamp=run.completed_at,
                    event_type="investigation.completed",
                    description=run.status.value,
                    metadata={"error_summary": run.error_summary} if run.error_summary else {},
                )
            )

    proposed_actions = db.query(ProposedAction).filter_by(incident_id=incident.id).all()
    for action in proposed_actions:
        entries.append(
            TimelineEntry(
                timestamp=action.created_at,
                event_type="action.proposed",
                description=f"{action.action_type} ({action.risk_level.value} risk)",
            )
        )
        for approval in action.approvals:
            entries.append(
                TimelineEntry(
                    timestamp=approval.decided_at,
                    event_type=f"action.{approval.decision.value}",
                    description=action.action_type,
                    metadata={"comment": approval.comment} if approval.comment else {},
                )
            )
        for execution in action.executions:
            entries.append(
                TimelineEntry(
                    timestamp=execution.executed_at,
                    event_type="action.executed",
                    description=action.action_type,
                    metadata=execution.result,
                )
            )

    entries.sort(key=lambda e: e.timestamp)
    return IncidentTimelineOut(incident_id=incident.id, entries=entries)


@router.post("/{incident_id}/investigate", response_model=InvestigationRunOut)
def investigate(
    incident_id: uuid.UUID,
    request: InvestigateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> InvestigationRunOut:
    incident = db.get(Incident, incident_id)
    if incident is None or incident.workspace_id != user.workspace_id:
        raise NotFoundError("Incident not found")
    if not request.force_rerun and incident.investigation_runs:
        raise ConflictError("Incident already has an investigation; pass force_rerun=true to re-run")

    repository = db.get(Repository, incident.repository_id)
    updated = investigate_workflow_failure(db, repository=repository, external_run_id=incident.external_run_id)
    latest_run = updated.investigation_runs[-1]
    return InvestigationRunOut.model_validate(latest_run)


@router.post("/{incident_id}/feedback", response_model=IncidentDetailOut)
def submit_feedback(
    incident_id: uuid.UUID,
    request: IncidentFeedbackRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> IncidentDetailOut:
    """FR-18: feedback capture for future knowledge ingestion."""
    incident = db.get(Incident, incident_id)
    if incident is None or incident.workspace_id != user.workspace_id:
        raise NotFoundError("Incident not found")
    incident.feedback_useful = request.useful
    incident.feedback_confirmed_root_cause = request.confirmed_root_cause
    db.commit()
    db.refresh(incident)
    latest_run = incident.investigation_runs[-1] if incident.investigation_runs else None
    out = IncidentDetailOut.model_validate(incident)
    out.report = latest_run.report_json if latest_run else None
    return out
