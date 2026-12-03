import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.risk import RiskLevel


class RiskAssessmentRequest(BaseModel):
    # Optional: defaults to the PR number in the URL path when omitted (an
    # empty JSON body `{}` is how the frontend's "assess" button calls this).
    pull_request_ref: str | None = None


class RiskAssessmentOut(BaseModel):
    id: uuid.UUID
    repository_id: uuid.UUID
    pull_request_ref: str
    score: int
    level: RiskLevel
    factors_json: dict
    ai_rationale: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
