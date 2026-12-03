import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.action import ActionStatus
from app.models.risk import RiskLevel


class ProposedActionOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    action_type: str
    parameters_json: dict
    risk_level: RiskLevel
    status: ActionStatus
    created_by_agent: str
    rationale: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ActionDecisionRequest(BaseModel):
    comment: str | None = None


class ActionExecutionOut(BaseModel):
    id: uuid.UUID
    provider_operation_id: str | None
    result: dict
    executed_at: datetime

    model_config = {"from_attributes": True}
