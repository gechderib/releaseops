from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db, pagination_params, require_role
from app.models.audit import AuditEvent
from app.models.user import User
from app.schemas.audit import AuditEventListOut, AuditEventOut

router = APIRouter(prefix="/api/v1/audit-events", tags=["audit"])


@router.get("", response_model=AuditEventListOut)
def list_audit_events(
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("administrator", "eng_lead")),
) -> AuditEventListOut:
    pagination = pagination_params(page, page_size)
    query = db.query(AuditEvent).filter(
        (AuditEvent.workspace_id == user.workspace_id) | (AuditEvent.workspace_id.is_(None))
    )
    total = query.count()
    items = (
        query.order_by(AuditEvent.created_at.desc())
        .offset(pagination["offset"])
        .limit(pagination["limit"])
        .all()
    )
    return AuditEventListOut(items=[AuditEventOut.model_validate(i) for i in items], total=total)
