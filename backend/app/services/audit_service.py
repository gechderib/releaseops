import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditEvent


def record_event(
    db: Session,
    *,
    workspace_id: uuid.UUID | None,
    actor_type: str,
    actor_id: str | None,
    event_type: str,
    target_reference: str | None = None,
    metadata: dict | None = None,
) -> AuditEvent:
    """Insert-only audit trail (FR-17). No update/delete path is exposed anywhere
    in the app, approximating an immutable-style history for this MVP."""
    event = AuditEvent(
        workspace_id=workspace_id,
        actor_type=actor_type,
        actor_id=actor_id,
        event_type=event_type,
        target_reference=target_reference,
        metadata_json=metadata or {},
    )
    db.add(event)
    db.flush()
    return event
