"""Idempotent seed of sample runbooks/resolved incidents (FR-08), one per mock
GitHub failure scenario (see app/connectors/github_mock.py) so a demo walking
through several incidents reliably exercises the RAG 'knowledge found' path,
not just the honest 'none found' fallback.
"""

import logging

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.knowledge import KnowledgeSource, KnowledgeSourceType
from app.models.workspace import Workspace
from app.seed.seed_data import DEMO_WORKSPACE_NAME
from app.services.knowledge_service import ingest_knowledge_source

logger = logging.getLogger(__name__)

SAMPLE_SOURCES = [
    (
        KnowledgeSourceType.RUNBOOK,
        "Checkout pricing test failures",
        "When tests/test_checkout.py assertions on totals start failing after a "
        "pricing or discount change, check app/pricing/discounts.py for rounding "
        "changes. Decimal rounding mode changes are the most common cause. "
        "Confirm the expected total in the test matches the intended business "
        "rule before changing the test rather than the code.",
    ),
    (
        KnowledgeSourceType.RESOLVED_INCIDENT,
        "TypeScript build failure after invoice schema change",
        "Root cause: a field was renamed on the Invoice type without updating "
        "all consumers. Fix: run `npm run build` locally before pushing schema "
        "changes, and grep for the old field name across src/components before "
        "renaming.",
    ),
    (
        KnowledgeSourceType.RUNBOOK,
        "payments-api integration test timeout",
        "When the payments-api service times out during integration tests, "
        "check the healthcheck interval and any recent base image bumps in "
        "docker-compose.ci.yml. Increase the healthcheck start period if the "
        "image recently grew heavier, and confirm the service's own startup "
        "logs for a slow migration step.",
    ),
    (
        KnowledgeSourceType.RESOLVED_INCIDENT,
        "pip dependency conflict after package-a bump",
        "Root cause: package-a's new major version required a newer httpx than "
        "package-b allowed. Fix: pin package-a to the prior minor version until "
        "package-b's maintainers release a compatible update, and add a "
        "dependency-conflict check to CI.",
    ),
    (
        KnowledgeSourceType.RUNBOOK,
        "Flaky notification retry test",
        "test_telegram_retry_backoff is known to be flaky under load due to a "
        "mocked sleep call racing with the retry loop. Re-run once before "
        "escalating; a permanent fix is tracked separately to make the mock "
        "deterministic.",
    ),
]


def seed(db: Session) -> None:
    workspace = db.query(Workspace).filter_by(name=DEMO_WORKSPACE_NAME).first()
    if workspace is None:
        logger.warning("Demo workspace not found; run app.seed.seed_data first")
        return

    for source_type, title, text in SAMPLE_SOURCES:
        existing = db.query(KnowledgeSource).filter_by(workspace_id=workspace.id, title=title).first()
        if existing is not None:
            continue
        source = KnowledgeSource(
            workspace_id=workspace.id, source_type=source_type, title=title, raw_text=text
        )
        db.add(source)
        db.commit()
        db.refresh(source)
        ingest_knowledge_source(db, source)
        logger.info("Seeded knowledge source %s", title)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
