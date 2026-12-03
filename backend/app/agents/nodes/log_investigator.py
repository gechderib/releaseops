import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import LogAnalysisOutput

_FALLBACK = LogAnalysisOutput(
    failure_category="unknown",
    error_excerpts=[],
    candidate_causes=["Log analysis failed; see step_errors for the underlying cause."],
    confidence=0.0,
)


def log_investigator_node(state: InvestigationState) -> dict:
    start = time.monotonic()
    try:
        output = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Log Investigator. Identify the failure category, the "
                "most relevant error excerpts, and plausible candidate causes from "
                "the provided CI logs."
            ),
            schema=LogAnalysisOutput,
            context={"logs": state.logs, "evidence_source_id": f"workflow_log:{state.run_id}"},
        )
        status, error = "completed", None
    except NodeExecutionError as exc:
        output, status, error = _FALLBACK, "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="log_investigator", status=status, duration_ms=duration_ms, error=error
    )
    update["log_analysis"] = output.model_dump()
    return update
