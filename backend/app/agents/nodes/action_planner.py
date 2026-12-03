import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import ActionPlanOutput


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
                "incident report to a concrete, allowlisted action with "
                "parameters. Never propose an action outside the allowlist."
            ),
            schema=ActionPlanOutput,
            context={
                "incident_report": state.synthesis_report,
                "repo_external_id": state.repo_external_id,
                "run_id": state.run_id,
            },
        )
        status, error = "completed", None
    except NodeExecutionError as exc:
        plan, status, error = ActionPlanOutput(proposed_actions=[]), "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="action_planner", status=status, duration_ms=duration_ms, error=error
    )
    update["action_plan"] = plan.model_dump()
    return update
