from functools import lru_cache

from app.llm.base import EmbeddingClient, LLMClient
from app.llm.embeddings_real import RealEmbeddingClient
from app.llm.gemini_real import RealGeminiClient


@lru_cache
def get_llm_client() -> LLMClient:
    return RealGeminiClient()


@lru_cache
def get_embedding_client() -> EmbeddingClient:
    return RealEmbeddingClient()
