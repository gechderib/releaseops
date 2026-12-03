import time

from app.agents.retry import NodeExecutionError, generate_with_retry
from app.agents.state import InvestigationState, step_bookkeeping
from app.llm.factory import get_llm_client
from app.schemas.agent_outputs import NotificationOutput


def _fallback_notification(state: InvestigationState) -> NotificationOutput:
    text = (
        f"Investigation for incident {state.incident_id} could not produce a "
        "full report; manual review is recommended."
    )
    return NotificationOutput(dashboard_summary_markdown=text, telegram_text=f"⚠️ {text}")


def notification_node(state: InvestigationState) -> dict:
    start = time.monotonic()
    if not state.synthesis_report:
        output = _fallback_notification(state)
        status, error = "failed", "No incident report available to notify from."
    else:
        try:
            output = generate_with_retry(
                get_llm_client(),
                prompt=(
                    "You are the Notification/Reporting node. Format a concise "
                    "dashboard summary (Markdown) and a short Telegram message "
                    "for this incident. Never include raw log excerpts, secrets, "
                    "or tokens in the Telegram text."
                ),
                schema=NotificationOutput,
                context={
                    "incident_report": state.synthesis_report,
                    "risk_level": (state.risk_assessment or {}).get("level"),
                },
            )
            status, error = "completed", None
        except NodeExecutionError as exc:
            output, status, error = _fallback_notification(state), "failed", str(exc)

    duration_ms = int((time.monotonic() - start) * 1000)
    update = step_bookkeeping(
        state, node_name="notification", status=status, duration_ms=duration_ms, error=error
    )
    update["notification_payload"] = output.model_dump()
    return update
