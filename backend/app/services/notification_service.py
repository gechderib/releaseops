from sqlalchemy.orm import Session

from app.connectors.factory import get_telegram_notifier
from app.models.incident import Incident
from app.models.workspace import Workspace


def notify_workspace(db: Session, incident: Incident, text: str) -> None:
    """Sends a Telegram notification for this incident's workspace, if one is
    configured. Silently no-ops otherwise -- notification delivery is best
    effort and must never block the investigation/approval flow (FR-14)."""
    workspace = db.get(Workspace, incident.workspace_id)
    chat_id = (workspace.settings or {}).get("telegram_chat_id") if workspace else None
    if not chat_id:
        return
    get_telegram_notifier().send_message(chat_id, text)
