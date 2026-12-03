import hashlib
import math
import re

from app.config import get_settings
from app.llm.base import EmbeddingClient

settings = get_settings()

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def _token_vector(token: str, dim: int) -> list[float]:
    """A deterministic pseudo-random unit-ish vector for a single token, built
    by hashing (token, dimension-index) pairs. Equivalent to a toy feature-hashing
    word embedding: the same token always maps to the same vector."""
    vector: list[float] = []
    counter = 0
    while len(vector) < dim:
        digest = hashlib.sha256(f"{token}:{counter}".encode()).digest()
        for i in range(0, len(digest), 4):
            if len(vector) >= dim:
                break
            value = int.from_bytes(digest[i : i + 4], "big") / 2**32  # [0, 1)
            vector.append(value * 2 - 1)  # [-1, 1)
        counter += 1
    return vector


class MockEmbeddingClient(EmbeddingClient):
    """Bag-of-tokens pseudo-embedding: sums a deterministic per-token vector for
    every significant word in the text, then L2-normalizes.

    This is a toy feature-hashing embedding, not a trained model, but it gives
    text sharing vocabulary (e.g. "timeout" / "payments-api") measurably closer
    cosine distance than unrelated text -- enough for pgvector similarity
    search to behave sensibly in a demo with zero external credentials. Same
    text always produces the same vector, so retrieval stays stable across
    re-ingestion and re-runs.
    """

    def embed(self, text: str) -> list[float]:
        dim = settings.embedding_dim
        tokens = _TOKEN_PATTERN.findall(text.lower())
        if not tokens:
            tokens = ["empty"]
        vector = [0.0] * dim
        for token in tokens:
            token_vec = _token_vector(token, dim)
            for i in range(dim):
                vector[i] += token_vec[i]
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]
