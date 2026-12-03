import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.errors import IntegrationUnavailableError
from app.llm.base import LLMClient

T = TypeVar("T", bound=BaseModel)


class NodeExecutionError(Exception):
    """Raised when an LLM-backed node exhausts its bounded retry budget.

    Callers (agent nodes) catch this, mark their own step failed, and let the
    graph continue in degraded mode (SRS Section 18: 'provide partial
    investigation if safe') rather than crashing the whole run.
    """


def generate_with_retry(
    llm_client: LLMClient,
    *,
    prompt: str,
    schema: type[T],
    context: dict[str, Any],
    max_retries: int = 2,
) -> T:
    last_error: Exception | None = None
    attempt_context = dict(context)
    for attempt in range(max_retries + 1):
        try:
            return llm_client.generate_structured(prompt=prompt, schema=schema, context=attempt_context)
        except (ValueError, IntegrationUnavailableError) as exc:
            last_error = exc
            attempt_context = {**context, "previous_attempt_error": str(exc)}
            if attempt < max_retries:
                time.sleep(0)  # placeholder for backoff; synchronous mock calls are instant
                continue
    raise NodeExecutionError(
        f"Exhausted {max_retries + 1} attempts generating {schema.__name__}: {last_error}"
    ) from last_error
