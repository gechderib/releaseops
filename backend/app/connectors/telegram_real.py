from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import TelegramNotifier
from app.errors import IntegrationUnavailableError

settings = get_settings()


class RealTelegramNotifier(TelegramNotifier):
    def send_message(self, chat_id: str, text: str) -> dict[str, Any]:
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        try:
            resp = httpx.post(url, json={"chat_id": chat_id, "text": text}, timeout=10.0)
        except httpx.HTTPError as exc:
            raise IntegrationUnavailableError("Telegram sendMessage request failed") from exc
        if resp.status_code >= 500 or resp.status_code == 429:
            raise IntegrationUnavailableError(f"Telegram unavailable ({resp.status_code})")
        try:
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise IntegrationUnavailableError(
                f"Telegram sendMessage returned {resp.status_code}: {resp.text[:300]}"
            ) from exc
        return resp.json()
