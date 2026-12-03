import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.incident import IncidentSeverity, IncidentStatus


class EvidenceOut(BaseModel):
    id: uuid.UUID
    source_type: str
    source_reference: str
    excerpt: str
    metadata_json: dict
    collected_at: datetime

    model_config = {"from_attributes": True}


class IncidentOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    repository_id: uuid.UUID
    external_run_id: str
    title: str
    status: IncidentStatus
    severity: IncidentSeverity
    first_seen_at: datetime
    resolved_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentDetailOut(IncidentOut):
    evidence: list[EvidenceOut] = []
    report: dict | None = None
    feedback_useful: bool | None = None
    feedback_confirmed_root_cause: str | None = None


class IncidentListOut(BaseModel):
    items: list[IncidentOut]
    total: int


class IncidentFeedbackRequest(BaseModel):
    useful: bool
    confirmed_root_cause: str | None = None


class TimelineEntry(BaseModel):
    timestamp: datetime
    event_type: str
    description: str
    metadata: dict = {}


class IncidentTimelineOut(BaseModel):
    incident_id: uuid.UUID
    entries: list[TimelineEntry]
