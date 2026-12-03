import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import ChangeAnalysisOutput

_FALLBACK = ChangeAnalysisOutput(
    related_changes=[],
    supporting_context="Change analysis failed; see step_errors for the underlying cause.",
)


def change_investigator_node(state: InvestigationState) -> dict:
    start = time.monotonic()
    try:
        output = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Change Investigator. Review the commit and changed "
                "files and describe any plausible (not asserted-causal) "
                "relationship to the failure."
            ),
            schema=ChangeAnalysisOutput,
            context={
                "changed_files": state.changed_files,
                "commit_sha": state.commit_sha,
                "commit_message": state.commit_message,
            },
        )
        status, error = "completed", None
    except NodeExecutionError as exc:
        output, status, error = _FALLBACK, "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="change_investigator", status=status, duration_ms=duration_ms, error=error
    )
    update["change_analysis"] = output.model_dump()
    return update
