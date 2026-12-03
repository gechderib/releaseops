import logging
from typing import Any

from app.connectors.base import TelegramNotifier

logger = logging.getLogger("telegram.mock")


class MockTelegramNotifier(TelegramNotifier):
    """Never touches a real bot token -- logs the formatted message instead.

    Structurally cannot leak a real token or send to a real chat, since it has
    no credential to read in the first place.
    """

    def send_message(self, chat_id: str, text: str) -> dict[str, Any]:
        logger.info("MOCK telegram send to chat_id=%s: %s", chat_id, text)
        return {"ok": True, "mock": True, "chat_id": chat_id}
