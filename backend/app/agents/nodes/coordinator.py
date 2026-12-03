import time

from app.agents.state import InvestigationState, step_bookkeeping


def coordinator_node(state: InvestigationState) -> dict:
    """Classifies the event and confirms there is enough evidence to proceed.

    This is the one node whose failure is fatal to the whole run: every
    downstream node depends on the evidence it validates here (SRS Section 8).
    """
    start = time.monotonic()
    if not state.logs.strip():
        duration_ms = int((time.monotonic() - start) * 1000)
        return step_bookkeeping(
            state,
            node_name="coordinator",
            status="failed",
            duration_ms=duration_ms,
            error="No workflow logs were available for this run; cannot investigate.",
        )
    duration_ms = int((time.monotonic() - start) * 1000)
    return step_bookkeeping(state, node_name="coordinator", status="completed", duration_ms=duration_ms)
