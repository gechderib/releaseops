import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RiskAssessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "risk_assessments"

    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("repositories.id"), nullable=False
    )
    pull_request_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel, name="risk_level"), nullable=False)
    # Deterministic signal breakdown (Section 9) — the only source of `score`.
    factors_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    # AI-generated contextual explanation only. Deliberately a separate column
    # with no numeric field in its schema, so the LLM cannot silently alter
    # the deterministic score (SRS Section 9 requirement).
    ai_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
