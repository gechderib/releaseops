from pydantic import BaseModel, Field


class InvestigationState(BaseModel):
    """LangGraph state for one investigation run (SRS Section 8).

    Populated with raw evidence before the graph starts; each node fills in
    its own output slot and records its own status/duration/error so the
    service layer can persist an AgentStep per node after the run completes.
    """

    # --- identifiers ---
    incident_id: str
    investigation_run_id: str
    workspace_id: str
    repository_id: str
    repo_external_id: str
    run_id: str
    workflow_name: str = "CI"

    # --- raw evidence (populated before graph start by evidence_service) ---
    logs: str = ""
    commit_sha: str = ""
    commit_message: str = ""
    changed_files: list[dict] = Field(default_factory=list)
    pull_request: dict | None = None
    ci_status: str | None = None
    recent_failure_rate: float | None = None

    # --- per-node outputs (dict form of the matching agent_outputs schema) ---
    log_analysis: dict | None = None
    change_analysis: dict | None = None
    knowledge_retrieval: dict | None = None
    risk_assessment: dict | None = None
    synthesis_report: dict | None = None
    action_plan: dict | None = None
    notification_payload: dict | None = None

    # --- execution bookkeeping, used to persist AgentStep rows afterwards ---
    step_status: dict[str, str] = Field(default_factory=dict)
    step_errors: dict[str, str] = Field(default_factory=dict)
    step_durations_ms: dict[str, int] = Field(default_factory=dict)

    def failed_step_names(self) -> list[str]:
        return [name for name, status in self.step_status.items() if status == "failed"]


def step_bookkeeping(
    state: InvestigationState,
    *,
    node_name: str,
    status: str,
    duration_ms: int,
    error: str | None = None,
) -> dict:
    """Returns the step_status/step_errors/step_durations_ms updates for a node's
    return dict, merging with whatever the state already has."""
    update = {
        "step_status": {**state.step_status, node_name: status},
        "step_durations_ms": {**state.step_durations_ms, node_name: duration_ms},
    }
    if error is not None:
        update["step_errors"] = {**state.step_errors, node_name: error}
    return update
