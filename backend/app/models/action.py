import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.risk import RiskLevel


class ActionStatus(str, enum.Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"
    FAILED = "failed"


class ApprovalDecision(str, enum.Enum):
    APPROVED = "approved"
    REJECTED = "rejected"


class ProposedAction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "proposed_actions"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(String(100), nullable=False)  # matches policy allowlist key
    parameters_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    risk_level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel, name="action_risk_level"), nullable=False)
    status: Mapped[ActionStatus] = mapped_column(
        Enum(ActionStatus, name="action_status"), default=ActionStatus.PROPOSED
    )
    created_by_agent: Mapped[str] = mapped_column(String(100), default="action_planner")
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    incident: Mapped["Incident"] = relationship()  # noqa: F821
    approvals: Mapped[list["Approval"]] = relationship(back_populates="proposed_action")
    executions: Mapped[list["ActionExecution"]] = relationship(back_populates="proposed_action")


class Approval(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "approvals"

    proposed_action_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("proposed_actions.id"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    decision: Mapped[ApprovalDecision] = mapped_column(
        Enum(ApprovalDecision, name="approval_decision"), nullable=False
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    proposed_action: Mapped["ProposedAction"] = relationship(back_populates="approvals")


class ActionExecution(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "action_executions"

    proposed_action_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("proposed_actions.id"), nullable=False
    )
    provider_operation_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    proposed_action: Mapped["ProposedAction"] = relationship(back_populates="executions")
