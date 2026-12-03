import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.errors import NotFoundError
from app.models.incident import Incident
from app.models.investigation import InvestigationRun
from app.models.user import User
from app.schemas.investigation import InvestigationRunOut

router = APIRouter(prefix="/api/v1/investigations", tags=["investigations"])


@router.get("/{run_id}", response_model=InvestigationRunOut)
def get_investigation(
    run_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> InvestigationRunOut:
    run = db.get(InvestigationRun, run_id)
    if run is None:
        raise NotFoundError("Investigation run not found")
    incident = db.get(Incident, run.incident_id)
    if incident is None or incident.workspace_id != user.workspace_id:
        raise NotFoundError("Investigation run not found")
    return InvestigationRunOut.model_validate(run)
