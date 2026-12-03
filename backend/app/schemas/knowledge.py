import uuid

from pydantic import BaseModel

from app.models.knowledge import IngestionStatus, KnowledgeSourceType


class KnowledgeSourceCreate(BaseModel):
    source_type: KnowledgeSourceType
    title: str
    raw_text: str


class KnowledgeSourceOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    source_type: KnowledgeSourceType
    title: str
    version: int
    ingestion_status: IngestionStatus

    model_config = {"from_attributes": True}
