import hashlib
import hmac
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models.repository import Repository
from app.models.webhook_event import WebhookEvent, WebhookProcessingStatus
from app.services import audit_service
from app.services.investigation_service import investigate_workflow_failure

logger = logging.getLogger(__name__)
settings = get_settings()

MAX_RETRY_COUNT = 5
BACKOFF_BASE_SECONDS = 30


def verify_signature(secret: str, body: bytes, signature_header: str | None) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def _extract_run_info(payload: dict) -> tuple[str | None, str | None, str | None]:
    """Returns (repo_full_name, run_id, conclusion) from a GitHub
    workflow_run webhook payload, or Nones if the shape doesn't match."""
    repo_full_name = (payload.get("repository") or {}).get("full_name")
    workflow_run = payload.get("workflow_run") or {}
    run_id = workflow_run.get("id")
    conclusion = workflow_run.get("conclusion")
    return repo_full_name, (str(run_id) if run_id is not None else None), conclusion


def accept_webhook(
    db: Session, *, body: bytes, signature_header: str | None, delivery_id: str | None, event_type: str, payload: dict
) -> tuple[WebhookEvent | None, bool, bool]:
    """Returns (webhook_event, duplicate, signature_valid).

    On an invalid signature, nothing is persisted except a security AuditEvent
    (SRS Section 18: reject + audit, no processing) and webhook_event is None.
    """
    if not verify_signature(settings.github_webhook_secret, body, signature_header):
        audit_service.record_event(
            db,
            workspace_id=None,
            actor_type="system",
            actor_id=None,
            event_type="webhook.signature_invalid",
            target_reference=delivery_id,
            metadata={"event_type": event_type},
        )
        db.commit()
        return None, False, False

    if delivery_id:
        existing = db.query(WebhookEvent).filter_by(provider="github", provider_delivery_id=delivery_id).first()
        if existing:
            return existing, True, True

    repo_full_name, _, _ = _extract_run_info(payload)
    repository = (
        db.query(Repository).filter_by(provider="github", external_repo_id=repo_full_name).first()
        if repo_full_name
        else None
    )

    webhook_event = WebhookEvent(
        provider="github",
        provider_delivery_id=delivery_id or str(uuid.uuid4()),
        repository_id=repository.id if repository else None,
        event_type=event_type,
        payload_reference=payload,
        processing_status=WebhookProcessingStatus.RECEIVED,
    )
    db.add(webhook_event)
    db.commit()
    db.refresh(webhook_event)
    return webhook_event, False, True


def process_webhook_event_by_id(webhook_event_id: uuid.UUID) -> None:
    """Processes one webhook event to completion (or schedules a retry).

    Opens its own DB session so it can run both from a FastAPI BackgroundTasks
    callback (after the request's session has closed) and from the
    APScheduler sweep (app/scheduler/jobs.py).
    """
    db = SessionLocal()
    try:
        event = db.get(WebhookEvent, webhook_event_id)
        if event is None or event.processing_status not in (
            WebhookProcessingStatus.RECEIVED,
            WebhookProcessingStatus.FAILED,
        ):
            return

        event.processing_status = WebhookProcessingStatus.PROCESSING
        db.commit()

        repo_full_name, run_id, conclusion = _extract_run_info(event.payload_reference)
        repository = db.get(Repository, event.repository_id) if event.repository_id else None

        if repository is None or run_id is None:
            event.processing_status = WebhookProcessingStatus.REJECTED
            event.error_summary = f"Unknown repository '{repo_full_name}' or missing workflow_run.id"
            db.commit()
            return

        if conclusion != "failure":
            event.processing_status = WebhookProcessingStatus.PROCESSED
            db.commit()
            return

        investigate_workflow_failure(db, repository=repository, external_run_id=run_id)
        event.processing_status = WebhookProcessingStatus.PROCESSED
        db.commit()
    except Exception as exc:
        db.rollback()
        event = db.get(WebhookEvent, webhook_event_id)
        if event is not None:
            event.retry_count += 1
            event.error_summary = str(exc)[:1000]
            if event.retry_count >= MAX_RETRY_COUNT:
                event.processing_status = WebhookProcessingStatus.FAILED
                event.next_attempt_at = None
            else:
                event.processing_status = WebhookProcessingStatus.FAILED
                delay = BACKOFF_BASE_SECONDS * (2 ** (event.retry_count - 1))
                event.next_attempt_at = datetime.now(UTC) + timedelta(seconds=delay)
            db.commit()
        logger.exception("Failed to process webhook event %s", webhook_event_id)
    finally:
        db.close()
