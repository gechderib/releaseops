import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.risk_engine.factors import extract_inputs_from_evidence
from app.risk_engine.scoring import compute_score
from app.schemas.agent_outputs import RiskRationaleOutput


def risk_analyst_node(state: InvestigationState) -> dict:
    """Computes the deterministic score first (never fails -- missing inputs
    just get a neutral default, SRS Section 9), then separately asks the LLM
    for rationale only. The rationale schema has no score field, so the LLM
    cannot alter the number even if it tried."""
    start = time.monotonic()
    inputs = extract_inputs_from_evidence(
        ci_status=state.ci_status,
        changed_files=state.changed_files,
        recent_failure_rate=state.recent_failure_rate,
    )
    result = compute_score(inputs)

    try:
        rationale = generate_with_retry(
            get_llm_client(),
            prompt=(
                "You are the Risk Analyst. Explain, in plain language, which risk "
                "factors contributed most to this release risk score. Do not "
                "invent a different score -- only explain the given factors."
            ),
            schema=RiskRationaleOutput,
            context={"factors": result["factors_json"], "missing_inputs": result["missing_inputs"]},
        )
        status, error = "completed", None
        ai_rationale = rationale.rationale_text
        highlighted = rationale.highlighted_factors
    except NodeExecutionError as exc:
        status, error = "failed", str(exc)
        ai_rationale = None
        highlighted = []

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="risk_analyst", status=status, duration_ms=duration_ms, error=error
    )
    update["risk_assessment"] = {
        "score": result["score"],
        "level": result["level"].value,
        "factors_json": result["factors_json"],
        "ai_rationale": ai_rationale,
        "highlighted_factors": highlighted,
    }
    return update
