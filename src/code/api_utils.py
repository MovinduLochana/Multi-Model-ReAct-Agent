"""
API Utilities & Resiliency Module for Ashen Era Lore Master.

Provides exponential backoff retries using the tenacity library for LLM and
Embedding API calls to guard against HTTP 429 rate limits, network timeouts,
and upstream server errors during hackathon evaluations and live demos.
"""

import logging
from typing import Any, Callable, TypeVar
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    before_sleep_log,
)
from langchain_openai import ChatOpenAI

logger = logging.getLogger("APIResiliency")

T = TypeVar("T")


def is_retryable_exception(exc: BaseException) -> bool:
    """
    Identifies if an exception should trigger an exponential backoff retry.
    Catches RateLimitError (HTTP 429), timeouts, connection resets, and 5xx server errors.
    """
    exc_name = type(exc).__name__
    exc_str = str(exc).lower()

    # Do not retry hard daily quota exhaustion or insufficient balance
    if any(k in exc_str for k in ("free-models-per-day", "daily limit", "insufficient_quota", "add credits", "daily reset")):
        return False

    # Rate limits (OpenAI, OpenRouter, Voyage)
    if "ratelimit" in exc_name.lower() or "429" in exc_str:
        return True


    # Network timeouts and connection drops
    if any(k in exc_name.lower() for k in ("timeout", "connectionerror", "apiconnection")):
        return True

    # Upstream server blips (500, 502, 503, 504)
    if any(code in exc_str for code in ("500", "502", "503", "504", "bad gateway", "service unavailable")):
        return True

    # OpenRouter upstream shared pool errors
    if "temporarily rate-limited" in exc_str or "upstream" in exc_str:
        return True

    return False


# Exponential backoff retry policy: 5 retries, starting at 2s (2s -> 4s -> 8s -> 16s -> 32s)
api_retry_policy = retry(
    reraise=True,
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=32),
    retry=retry_if_exception(is_retryable_exception),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)


@api_retry_policy
def resilient_call(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Executes any arbitrary callable with tenacity exponential backoff retry."""
    return func(*args, **kwargs)


class ResilientChatOpenAI(ChatOpenAI):
    """
    Custom ChatOpenAI subclass that automatically applies tenacity exponential backoff
    to all synchronous and asynchronous generation calls. Compatible with LangChain/LangGraph.
    """

    def _generate(self, *args: Any, **kwargs: Any) -> Any:
        @api_retry_policy
        def _exec():
            return super(ResilientChatOpenAI, self)._generate(*args, **kwargs)
        return _exec()

    async def _agenerate(self, *args: Any, **kwargs: Any) -> Any:
        @api_retry_policy
        async def _exec():
            return await super(ResilientChatOpenAI, self)._agenerate(*args, **kwargs)
        return await _exec()
