import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class InvestigationStatus(str, enum.Enum):
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentStepStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class InvestigationRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "investigation_runs"

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("incidents.id"), nullable=False
    )
    # Serialized LangGraph state snapshot (for inspection/debugging), not used
    # for resumable checkpointing in this MVP (see app/agents/graph.py).
    graph_state: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[InvestigationStatus] = mapped_column(
        Enum(InvestigationStatus, name="investigation_status"), default=InvestigationStatus.RUNNING
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    # Final synthesized IncidentReport (see app/schemas/agent_outputs.py), persisted
    # so the dashboard can render it without re-running the graph.
    report_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    incident: Mapped["Incident"] = relationship(back_populates="investigation_runs")  # noqa: F821
    steps: Mapped[list["AgentStep"]] = relationship(back_populates="investigation_run", order_by="AgentStep.created_at")


class AgentStep(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_steps"

    investigation_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("investigation_runs.id"), nullable=False
    )
    node_name: Mapped[str] = mapped_column(String(100), nullable=False)
    input_reference: Mapped[dict] = mapped_column(JSONB, default=dict)
    output_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[AgentStepStatus] = mapped_column(
        Enum(AgentStepStatus, name="agent_step_status"), default=AgentStepStatus.RUNNING
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    investigation_run: Mapped["InvestigationRun"] = relationship(back_populates="steps")
