import uuid
from collections import Counter
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.incident import Incident, IncidentStatus


def compute_reliability_analytics(db: Session, workspace_id: uuid.UUID, start: datetime, end: datetime) -> dict:
    """FR-16: incident count, failure categories, MTTA, MTTR, workflow failure
    rate -- computed from whatever data is actually available, with metrics
    that can't be derived reported as None rather than guessed."""
    incidents = (
        db.query(Incident)
        .filter(Incident.workspace_id == workspace_id, Incident.created_at >= start, Incident.created_at <= end)
        .all()
    )

    open_statuses = {IncidentStatus.OPEN, IncidentStatus.INVESTIGATING, IncidentStatus.AWAITING_APPROVAL}
    open_count = sum(1 for i in incidents if i.status in open_statuses)

    categories: Counter[str] = Counter()
    mtta_minutes: list[float] = []
    mttr_minutes: list[float] = []
    for incident in incidents:
        latest_run = incident.investigation_runs[-1] if incident.investigation_runs else None
        if latest_run and latest_run.report_json:
            categories[latest_run.report_json.get("failure_category", "unknown")] += 1
        if incident.acknowledged_at:
            mtta_minutes.append((incident.acknowledged_at - incident.first_seen_at).total_seconds() / 60)
        if incident.resolved_at:
            mttr_minutes.append((incident.resolved_at - incident.first_seen_at).total_seconds() / 60)

    return {
        "incident_count": len(incidents),
        "open_incident_count": open_count,
        "failure_categories": [
            {"category": category, "count": count} for category, count in categories.most_common()
        ],
        "mtta_minutes": sum(mtta_minutes) / len(mtta_minutes) if mtta_minutes else None,
        "mttr_minutes": sum(mttr_minutes) / len(mttr_minutes) if mttr_minutes else None,
        # Not derivable in this MVP: successful-run volume isn't ingested, only
        # failures are, so there is no denominator for a true failure rate.
        "workflow_failure_rate": None,
        "range_start": start.isoformat(),
        "range_end": end.isoformat(),
    }
