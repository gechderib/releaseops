import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.investigation import AgentStepStatus, InvestigationStatus


class AgentStepOut(BaseModel):
    id: uuid.UUID
    node_name: str
    status: AgentStepStatus
    output_json: dict | None
    duration_ms: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InvestigationRunOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    status: InvestigationStatus
    started_at: datetime | None
    completed_at: datetime | None
    error_summary: str | None
    report_json: dict | None
    steps: list[AgentStepOut] = []

    model_config = {"from_attributes": True}


class InvestigateRequest(BaseModel):
    force_rerun: bool = False
