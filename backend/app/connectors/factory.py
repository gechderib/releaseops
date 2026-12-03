from functools import lru_cache

from app.config import get_settings
from app.connectors.base import GitHubConnector, TelegramNotifier
from app.connectors.github_mock import MockGitHubConnector
from app.connectors.github_real import RealGitHubConnector
from app.connectors.telegram_mock import MockTelegramNotifier
from app.connectors.telegram_real import RealTelegramNotifier

settings = get_settings()


@lru_cache
def get_github_connector() -> GitHubConnector:
    if settings.use_mock_github():
        return MockGitHubConnector()
    return RealGitHubConnector()


@lru_cache
def get_telegram_notifier() -> TelegramNotifier:
    if settings.use_mock_telegram():
        return MockTelegramNotifier()
    return RealTelegramNotifier()
