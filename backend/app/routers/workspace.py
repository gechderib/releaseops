from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.workspace import WorkspaceSettingsOut, WorkspaceSettingsUpdate

router = APIRouter(prefix="/api/v1/workspace", tags=["workspace"])


@router.get("/settings", response_model=WorkspaceSettingsOut)
def get_workspace_settings(
    db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> WorkspaceSettingsOut:
    workspace = db.get(Workspace, user.workspace_id)
    return WorkspaceSettingsOut(**(workspace.settings or {}))


@router.patch("/settings", response_model=WorkspaceSettingsOut)
def update_workspace_settings(
    request: WorkspaceSettingsUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_role("administrator")),
) -> WorkspaceSettingsOut:
    workspace = db.get(Workspace, user.workspace_id)
    updated = {**(workspace.settings or {}), **request.model_dump(exclude_unset=True)}
    workspace.settings = updated
    db.commit()
    db.refresh(workspace)
    return WorkspaceSettingsOut(**(workspace.settings or {}))
