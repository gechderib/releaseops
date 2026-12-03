import enum
import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import get_settings
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

settings = get_settings()


class KnowledgeSourceType(str, enum.Enum):
    RUNBOOK = "runbook"
    RESOLVED_INCIDENT = "resolved_incident"
    DOCUMENTATION = "documentation"


class IngestionStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class KnowledgeSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_sources"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    source_type: Mapped[KnowledgeSourceType] = mapped_column(
        Enum(KnowledgeSourceType, name="knowledge_source_type"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    access_scope: Mapped[str] = mapped_column(String(50), default="workspace")
    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        Enum(IngestionStatus, name="knowledge_ingestion_status"), default=IngestionStatus.PENDING
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)

    chunks: Mapped[list["KnowledgeChunk"]] = relationship(back_populates="source")


class KnowledgeChunk(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "knowledge_chunks"

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("knowledge_sources.id"), nullable=False
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embedding_dim))
    metadata_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    source_location: Mapped[str] = mapped_column(String(200), default="")

    source: Mapped["KnowledgeSource"] = relationship(back_populates="chunks")
