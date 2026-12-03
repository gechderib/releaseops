import uuid
from datetime import datetime

from pydantic import BaseModel


class AuditEventOut(BaseModel):
    id: uuid.UUID
    actor_type: str
    actor_id: str | None
    event_type: str
    target_reference: str | None
    metadata_json: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditEventListOut(BaseModel):
    items: list[AuditEventOut]
    total: int
