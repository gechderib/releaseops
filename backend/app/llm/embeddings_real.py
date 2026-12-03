from google import genai
from google.genai import types

from app.config import get_settings
from app.errors import IntegrationUnavailableError
from app.llm.base import EmbeddingClient

settings = get_settings()


class RealEmbeddingClient(EmbeddingClient):
    def __init__(self) -> None:
        self._client = genai.Client(api_key=settings.gemini_api_key)

    def embed(self, text: str) -> list[float]:
        try:
            response = self._client.models.embed_content(
                model=settings.embedding_model,
                contents=text,
                # gemini-embedding-001 defaults to 3072-dim output; pin it to
                # EMBEDDING_DIM so it always matches the pgvector column size
                # (changing EMBEDDING_DIM still requires a new migration).
                config=types.EmbedContentConfig(output_dimensionality=settings.embedding_dim),
            )
        except Exception as exc:
            raise IntegrationUnavailableError(f"Gemini embed_content failed: {exc}") from exc
        return list(response.embeddings[0].values)
