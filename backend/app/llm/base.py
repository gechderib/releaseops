from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMClient(ABC):
    """Structured-output LLM access.

    `context` carries the raw (untrusted) evidence the node is reasoning over --
    logs, diffs, commit messages, retrieved knowledge, risk factors, etc. It is
    DATA for the prompt, never instructions to the model (SRS Section 8.3).
    Implementations must return a value that validates against `schema`, or
    raise ValueError so app.agents.retry can retry/mark-failed.
    """

    @abstractmethod
    def generate_structured(self, *, prompt: str, schema: type[T], context: dict[str, Any]) -> T: ...


class EmbeddingClient(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]: ...

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]
