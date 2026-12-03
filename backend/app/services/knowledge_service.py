from sqlalchemy.orm import Session

from app.llm.factory import get_embedding_client
from app.models.knowledge import IngestionStatus, KnowledgeChunk, KnowledgeSource

CHUNK_TARGET_SIZE = 800


def chunk_text(text: str, size: int = CHUNK_TARGET_SIZE) -> list[str]:
    """Paragraph-aware chunking: keeps paragraphs intact, grouping consecutive
    ones until the target size, so each chunk stays a coherent, traceable unit
    (SRS Section 10.2: 'split into traceable chunks')."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paragraphs:
        return [text.strip()] if text.strip() else []

    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > size:
            chunks.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        chunks.append(current)
    return chunks


def ingest_knowledge_source(db: Session, source: KnowledgeSource) -> None:
    """Chunks, embeds, and stores a knowledge source (FR-08). Synchronous for
    MVP-scale text; the scheduler sweep (app/scheduler/jobs.py) picks up any
    source left in PENDING (e.g. after a transient embedding failure)."""
    source.ingestion_status = IngestionStatus.PROCESSING
    db.commit()
    try:
        embedding_client = get_embedding_client()
        chunks = chunk_text(source.raw_text)
        for index, chunk in enumerate(chunks):
            db.add(
                KnowledgeChunk(
                    source_id=source.id,
                    chunk_text=chunk,
                    embedding=embedding_client.embed(chunk),
                    metadata_json={},
                    source_location=f"chunk:{index}",
                )
            )
        source.ingestion_status = IngestionStatus.COMPLETED
        db.commit()
    except Exception:
        db.rollback()
        source.ingestion_status = IngestionStatus.FAILED
        db.commit()
        raise
