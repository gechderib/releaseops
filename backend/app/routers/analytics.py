from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.analytics import ReliabilityAnalyticsOut
from app.services.analytics_service import compute_reliability_analytics

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/reliability", response_model=ReliabilityAnalyticsOut)
def get_reliability_analytics(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReliabilityAnalyticsOut:
    end = datetime.now(UTC)
    start = end - timedelta(days=days)
    result = compute_reliability_analytics(db, user.workspace_id, start, end)
    return ReliabilityAnalyticsOut(**result)
