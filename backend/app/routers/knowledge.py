import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, require_role
from app.models.knowledge import KnowledgeSource
from app.models.user import User
from app.schemas.knowledge import KnowledgeSourceCreate, KnowledgeSourceOut
from app.services.knowledge_service import ingest_knowledge_source

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])
logger = logging.getLogger(__name__)


@router.get("/sources", response_model=list[KnowledgeSourceOut])
def list_sources(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[KnowledgeSourceOut]:
    sources = db.query(KnowledgeSource).filter_by(workspace_id=user.workspace_id).all()
    return [KnowledgeSourceOut.model_validate(s) for s in sources]


@router.post("/sources", response_model=KnowledgeSourceOut, status_code=201)
def create_source(
    request: KnowledgeSourceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("administrator")),
) -> KnowledgeSourceOut:
    source = KnowledgeSource(
        workspace_id=user.workspace_id,
        source_type=request.source_type,
        title=request.title,
        raw_text=request.raw_text,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    try:
        ingest_knowledge_source(db, source)
    except Exception:
        logger.exception("Synchronous ingestion failed for source %s; sweep job will retry", source.id)
    db.refresh(source)
    return KnowledgeSourceOut.model_validate(source)
