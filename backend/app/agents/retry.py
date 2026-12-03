import random
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.errors import IntegrationUnavailableError
from app.llm.base import LLMClient

T = TypeVar("T", bound=BaseModel)

# Exponential backoff (with jitter) for transient provider errors (rate-limit/
# timeout/outage) -- confirmed necessary against the real Gemini free tier,
# which returns intermittent 503 "high demand" errors. Malformed-output
# retries (ValueError) get no delay: that's a model-output-quality issue, not
# server load, and the failed attempt is already appended to context so the
# next try can self-correct.
BACKOFF_BASE_SECONDS = 1.0
BACKOFF_MAX_SECONDS = 8.0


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
    max_retries: int = 3,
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
                if isinstance(exc, IntegrationUnavailableError):
                    delay = min(BACKOFF_MAX_SECONDS, BACKOFF_BASE_SECONDS * (2**attempt))
                    time.sleep(delay * (0.5 + random.random()))  # noqa: S311 -- jitter, not crypto
                continue
    raise NodeExecutionError(
        f"Exhausted {max_retries + 1} attempts generating {schema.__name__}: {last_error}"
    ) from last_error
