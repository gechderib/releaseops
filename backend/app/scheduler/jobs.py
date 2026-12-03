import logging
from datetime import UTC, datetime

from apscheduler.schedulers.background import BackgroundScheduler

from app.database import SessionLocal
from app.models.knowledge import IngestionStatus, KnowledgeSource
from app.models.webhook_event import WebhookEvent, WebhookProcessingStatus
from app.services.knowledge_service import ingest_knowledge_source
from app.services.webhook_service import process_webhook_event_by_id

logger = logging.getLogger("releasops.scheduler")

WEBHOOK_SWEEP_SECONDS = 15
KNOWLEDGE_SWEEP_SECONDS = 30


def sweep_pending_webhook_events() -> None:
    """FR-03 polling fallback + Section 18 backoff retry: picks up webhook
    events still RECEIVED, or FAILED whose next_attempt_at has elapsed."""
    db = SessionLocal()
    try:
        now = datetime.now(UTC)
        pending = (
            db.query(WebhookEvent)
            .filter(
                (WebhookEvent.processing_status == WebhookProcessingStatus.RECEIVED)
                | (
                    (WebhookEvent.processing_status == WebhookProcessingStatus.FAILED)
                    & (WebhookEvent.next_attempt_at.isnot(None))
                    & (WebhookEvent.next_attempt_at <= now)
                )
            )
            .all()
        )
        event_ids = [e.id for e in pending]
    finally:
        db.close()

    for event_id in event_ids:
        try:
            process_webhook_event_by_id(event_id)
        except Exception:
            logger.exception("Sweep failed to process webhook event %s", event_id)


def process_pending_knowledge_ingestion() -> None:
    db = SessionLocal()
    try:
        pending = db.query(KnowledgeSource).filter_by(ingestion_status=IngestionStatus.PENDING).all()
        for source in pending:
            try:
                ingest_knowledge_source(db, source)
            except Exception:
                logger.exception("Failed to ingest knowledge source %s", source.id)
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        sweep_pending_webhook_events, "interval", seconds=WEBHOOK_SWEEP_SECONDS, id="sweep_webhook_events"
    )
    scheduler.add_job(
        process_pending_knowledge_ingestion,
        "interval",
        seconds=KNOWLEDGE_SWEEP_SECONDS,
        id="process_knowledge_ingestion",
    )
    scheduler.start()
    return scheduler


def stop_scheduler(scheduler: BackgroundScheduler) -> None:
    scheduler.shutdown(wait=False)
