import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import IncidentReport


def synthesis_node(state: InvestigationState) -> dict:
    """Combines all prior findings into the structured incident report (SRS
    Section 8.2). Unlike the other nodes, a failure here is fatal to the whole
    investigation run -- the report IS the primary deliverable -- so the
    service layer checks this step specifically to decide run-level status."""
    start = time.monotonic()
    try:
        report = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Synthesis/Reviewer. Combine the log analysis, change "
                "analysis, and retrieved knowledge into a structured incident "
                "report. Clearly separate observed facts from hypotheses, cite "
                "evidence for every material claim, and call out missing or "
                "contradictory information instead of inventing a root cause. "
                "For recommended_actions, action_type MUST be exactly one of "
                "'github_create_issue' or 'github_rerun_workflow' -- these are "
                "the only two actions this system is allowed to take; do not "
                "describe a free-text remediation step as an action_type."
            ),
            schema=IncidentReport,
            context={
                "incident_id": state.incident_id,
                "investigation_id": state.investigation_run_id,
                "log_analysis": state.log_analysis,
                "change_analysis": state.change_analysis,
                "knowledge_retrieval": state.knowledge_retrieval,
                "failed_steps": state.failed_step_names(),
                "workflow_name": state.workflow_name,
                "repo_external_id": state.repo_external_id,
            },
        )
        status, error = "completed", None
    except NodeExecutionError as exc:
        report, status, error = None, "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="synthesis", status=status, duration_ms=duration_ms, error=error
    )
    update["synthesis_report"] = report.model_dump() if report else None
    return update
