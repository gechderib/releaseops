from pydantic import BaseModel


class FailureCategoryCount(BaseModel):
    category: str
    count: int


class ReliabilityAnalyticsOut(BaseModel):
    incident_count: int
    open_incident_count: int
    failure_categories: list[FailureCategoryCount]
    mtta_minutes: float | None
    mttr_minutes: float | None
    workflow_failure_rate: float | None
    range_start: str
    range_end: str
