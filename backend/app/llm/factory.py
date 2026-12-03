from functools import lru_cache

from app.config import get_settings
from app.llm.base import EmbeddingClient, LLMClient
from app.llm.embeddings_mock import MockEmbeddingClient
from app.llm.embeddings_real import RealEmbeddingClient
from app.llm.gemini_mock import MockGeminiClient
from app.llm.gemini_real import RealGeminiClient

settings = get_settings()


@lru_cache
def get_llm_client() -> LLMClient:
    if settings.use_mock_llm():
        return MockGeminiClient()
    return RealGeminiClient()


@lru_cache
def get_embedding_client() -> EmbeddingClient:
    if settings.use_mock_llm():
        return MockEmbeddingClient()
    return RealEmbeddingClient()
