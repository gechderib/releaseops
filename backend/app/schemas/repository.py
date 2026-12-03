import uuid

from pydantic import BaseModel


class RepositoryCreate(BaseModel):
    provider: str = "github"
    external_repo_id: str
    name: str
    configuration: dict = {}


class RepositoryOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    provider: str
    external_repo_id: str
    name: str
    configuration: dict
    enabled: bool

    model_config = {"from_attributes": True}
