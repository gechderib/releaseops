import time
import uuid
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.agents.state import InvestigationState, step_bookkeeping
from app.errors import IntegrationUnavailableError
from app.llm.factory import get_embedding_client
from app.models.knowledge import KnowledgeChunk, KnowledgeSource
from app.schemas.agent_outputs import KnowledgeRef, KnowledgeRetrievalOutput

TOP_K = 3
# Cosine distance above this is treated as "not actually relevant" -- pgvector
# cosine_distance ranges [0, 2]; this threshold is a reasonable scaffold default,
# not a tuned value, kept as a named constant.
RELEVANCE_DISTANCE_THRESHOLD = 0.85


def _build_query_text(state: InvestigationState) -> str:
    if state.log_analysis:
        parts = [state.log_analysis.get("failure_category", "")]
        parts += state.log_analysis.get("candidate_causes", [])
        return " ".join(parts) + " " + state.commit_message
    return state.logs[:500]


def make_knowledge_retriever_node(db: Session) -> Callable[[InvestigationState], dict]:
    def knowledge_retriever_node(state: InvestigationState) -> dict:
        start = time.monotonic()
        try:
            query_text = _build_query_text(state)
            query_vector = get_embedding_client().embed(query_text)
            rows = (
                db.query(
                    KnowledgeChunk,
                    KnowledgeChunk.embedding.cosine_distance(query_vector).label("distance"),
                )
                .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
                .filter(KnowledgeSource.workspace_id == uuid.UUID(state.workspace_id))
                .order_by("distance")
                .limit(TOP_K)
                .all()
            )
            refs = [
                KnowledgeRef(
                    document_id=str(chunk.source_id),
                    chunk_id=str(chunk.id),
                    title=chunk.source.title,
                    excerpt=chunk.chunk_text[:500],
                    relevance_score=max(0.0, round(1 - distance, 4)),
                )
                for chunk, distance in rows
                if distance <= RELEVANCE_DISTANCE_THRESHOLD
            ]
            output = KnowledgeRetrievalOutput(retrieved_knowledge=refs, none_found=not refs)
            status, error = "completed", None
        except IntegrationUnavailableError as exc:
            output = KnowledgeRetrievalOutput(retrieved_knowledge=[], none_found=True)
            status, error = "failed", str(exc)

        duration_ms = int((time.monotonic() - start) * 1000)
        update = step_bookkeeping(
            state, node_name="knowledge_retriever", status=status, duration_ms=duration_ms, error=error
        )
        update["knowledge_retrieval"] = output.model_dump()
        return update

    return knowledge_retriever_node
