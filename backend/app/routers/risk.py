import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.errors import NotFoundError
from app.models.repository import Repository
from app.models.user import User
from app.schemas.risk import RiskAssessmentOut, RiskAssessmentRequest
from app.services.risk_service import assess_pull_request_risk

router = APIRouter(prefix="/api/v1/pull-requests", tags=["risk"])


@router.post("/{repository_id}/{number}/risk-assessment", response_model=RiskAssessmentOut)
def create_risk_assessment(
    repository_id: uuid.UUID,
    number: int,
    request: RiskAssessmentRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RiskAssessmentOut:
    repository = db.get(Repository, repository_id)
    if repository is None or repository.workspace_id != user.workspace_id:
        raise NotFoundError("Repository not found")
    pull_request_ref = request.pull_request_ref if request and request.pull_request_ref else str(number)
    assessment = assess_pull_request_risk(db, repository=repository, pull_request_ref=pull_request_ref)
    return RiskAssessmentOut.model_validate(assessment)
