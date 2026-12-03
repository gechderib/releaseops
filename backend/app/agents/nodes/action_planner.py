import time
from typing import Any

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import ActionPlanOutput, ProposedActionOutput


def _build_parameters(action: ProposedActionOutput, state: InvestigationState) -> dict[str, Any]:
    """Fills in the GitHub-call-critical identifiers from trusted graph state
    -- never from the model's own output, since it reasons over untrusted
    log/diff content (SRS Section 8.3) and must not be able to redirect a
    mutation at an attacker-chosen repo/run."""
    if action.action_type == "github_create_issue":
        return {
            "repo_external_id": state.repo_external_id,
            "title": action.issue_title or f"[ReleaseOps] Incident in {state.repo_external_id}",
            "body": action.issue_body or action.rationale,
        }
    # action_type is Literal-constrained to exactly these two values.
    return {"repo_external_id": state.repo_external_id, "run_id": state.run_id}


def action_planner_node(state: InvestigationState) -> dict:
    """Maps recommended actions to the explicit allowlist (FR-11/FR-12). This
    node only ever PROPOSES actions -- it never executes anything. Execution
    happens solely via POST /actions/{id}/approve, a separate code path outside
    the graph (see app/policy/engine.py), so nothing here can self-resume into
    a mutation."""
    start = time.monotonic()
    if not state.synthesis_report:
        duration_ms = int((time.monotonic() - start) * 1000)
        update = step_bookkeeping(
            state,
            node_name="action_planner",
            status="failed",
            duration_ms=duration_ms,
            error="No incident report available to plan actions from.",
        )
        update["action_plan"] = {"proposed_actions": []}
        return update

    try:
        plan = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Action Planner. Map each recommended action in the "
                "incident report to a concrete, allowlisted action. action_type "
                "MUST be exactly 'github_create_issue' or 'github_rerun_workflow' "
                "-- never a free-text description. For github_create_issue, "
                "write a concise issue_title and issue_body from the incident "
                "report; leave them unset for github_rerun_workflow."
            ),
            schema=ActionPlanOutput,
            context={"incident_report": state.synthesis_report},
        )
        status, error = "completed", None
    except NodeExecutionError as exc:
        plan, status, error = ActionPlanOutput(proposed_actions=[]), "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="action_planner", status=status, duration_ms=duration_ms, error=error
    )
    update["action_plan"] = {
        "proposed_actions": [
            {
                "action_type": a.action_type,
                "parameters": _build_parameters(a, state),
                "risk_level": a.risk_level,
                "requires_approval": a.requires_approval,
                "rationale": a.rationale,
            }
            for a in plan.proposed_actions
        ]
    }
    return update
