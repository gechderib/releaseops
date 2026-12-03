from functools import lru_cache

from app.connectors.base import GitHubConnector, TelegramNotifier
from app.connectors.github_real import RealGitHubConnector
from app.connectors.telegram_real import RealTelegramNotifier


@lru_cache
def get_github_connector() -> GitHubConnector:
    return RealGitHubConnector()


@lru_cache
def get_telegram_notifier() -> TelegramNotifier:
    return RealTelegramNotifier()
