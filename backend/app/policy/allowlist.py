from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.action import ProposedAction
from app.models.repository import Repository


class CreateIssueParams(BaseModel):
    repo_external_id: str
    title: str
    body: str


class RerunWorkflowParams(BaseModel):
    repo_external_id: str
    run_id: str


def _repo_enabled(db: Session, repo_external_id: str) -> bool:
    repo = db.query(Repository).filter_by(external_repo_id=repo_external_id).first()
    return repo is not None and repo.enabled


@dataclass(frozen=True)
class ActionPolicy:
    required_roles: frozenset[str]
    param_schema: type[BaseModel]
    eligibility_check: Callable[[Session, ProposedAction], bool]


def _create_issue_eligible(db: Session, action: ProposedAction) -> bool:
    params = CreateIssueParams.model_validate(action.parameters_json)
    return _repo_enabled(db, params.repo_external_id)


def _rerun_workflow_eligible(db: Session, action: ProposedAction) -> bool:
    params = RerunWorkflowParams.model_validate(action.parameters_json)
    return _repo_enabled(db, params.repo_external_id)


ALLOWLISTED_ACTIONS: dict[str, ActionPolicy] = {
    "github_create_issue": ActionPolicy(
        required_roles=frozenset({"devops_sre", "eng_lead", "administrator"}),
        param_schema=CreateIssueParams,
        eligibility_check=_create_issue_eligible,
    ),
    "github_rerun_workflow": ActionPolicy(
        required_roles=frozenset({"devops_sre", "administrator"}),
        param_schema=RerunWorkflowParams,
        eligibility_check=_rerun_workflow_eligible,
    ),
}
