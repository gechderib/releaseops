from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, require_role
from app.models.repository import Repository
from app.models.user import User
from app.schemas.repository import RepositoryCreate, RepositoryOut

router = APIRouter(prefix="/api/v1/repositories", tags=["repositories"])


@router.get("", response_model=list[RepositoryOut])
def list_repositories(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[RepositoryOut]:
    repos = db.query(Repository).filter_by(workspace_id=user.workspace_id).all()
    return [RepositoryOut.model_validate(r) for r in repos]


@router.post("", response_model=RepositoryOut, status_code=201)
def create_repository(
    request: RepositoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("administrator")),
) -> RepositoryOut:
    repo = Repository(
        workspace_id=user.workspace_id,
        provider=request.provider,
        external_repo_id=request.external_repo_id,
        name=request.name,
        configuration=request.configuration,
        enabled=True,
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return RepositoryOut.model_validate(repo)
