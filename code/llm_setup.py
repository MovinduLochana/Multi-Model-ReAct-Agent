"""
LLM & Embeddings Setup Module for Ashen Era Lore Master (Phase 4 Production).

Provides production model initialization:
- OpenRouter LLM orchestrator (Claude 3.5 Sonnet / GPT-4o) with tenacity retry
- Voyage AI (voyage-large-2) embeddings with graceful fallback to local ONNX
- Startup environment validation for fail-fast error reporting
"""

import sys
import logging
from typing import List, Optional
from langchain_core.embeddings import Embeddings
from api_utils import ResilientChatOpenAI, api_retry_policy
import config

logger = logging.getLogger("LLMSetup")


class VoyageEmbeddingsWrapper(Embeddings):
    """
    Voyage AI embeddings client (voyage-large-2) wrapped with tenacity
    exponential backoff retry for production-grade rate-limit resilience.
    """

    def __init__(self, api_key: str, model: str = "voyage-large-2"):
        import voyageai
        self.client = voyageai.Client(api_key=api_key)
        self.model = model

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        @api_retry_policy
        def _exec():
            # voyageai handles batching internally or chunks if large
            res = self.client.embed(texts=texts, model=self.model, input_type="document")
            return res.embeddings

        return _exec()

    def embed_query(self, text: str) -> List[float]:
        @api_retry_policy
        def _exec():
            res = self.client.embed(texts=[text], model=self.model, input_type="query")
            return res.embeddings[0]

        return _exec()


class LocalChromaEmbeddings(Embeddings):
    """
    Zero-cost, local ONNX-based embedding model (all-MiniLM-L6-v2) powered by ChromaDB.
    Requires no external API keys or cloud access.
    """

    def __init__(self):
        import chromadb.utils.embedding_functions as ef
        self._ef = ef.DefaultEmbeddingFunction()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._ef(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._ef([text])[0]


class ResilientEmbeddingsWrapper(Embeddings):
    """Wraps any LangChain Embeddings model with tenacity exponential backoff retries."""

    def __init__(self, base_embeddings: Embeddings):
        self._base = base_embeddings

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        @api_retry_policy
        def _exec():
            return self._base.embed_documents(texts)
        return _exec()

    def embed_query(self, text: str) -> List[float]:
        @api_retry_policy
        def _exec():
            return self._base.embed_query(text)
        return _exec()


def validate_environment(strict: bool = True) -> dict:
    """
    Validates required production environment settings.
    If strict=True, raises RuntimeError on critical missing keys.
    Returns status report dictionary.
    """
    status = {"valid": True, "errors": [], "warnings": []}

    # Validate OpenRouter / LLM Key
    if not config.OPENAI_API_KEY:
        status["valid"] = False
        msg = (
            "CRITICAL: OPENAI_API_KEY is missing! "
            "Please set your OpenRouter or OpenAI API key in 'code/.env' before launching the application."
        )
        status["errors"].append(msg)
        if strict:
            logger.error(msg)
            raise RuntimeError(msg)

    # Validate Embeddings
    voyage_key = config.VOYAGE_API_KEY or config.EMBEDDING_API_KEY
    if config.EMBEDDING_PROVIDER == "voyage" and not voyage_key:
        warn = (
            "VOYAGE_API_KEY not found in .env while EMBEDDING_PROVIDER is 'voyage'. "
            "System will automatically fallback to local ONNX embeddings (all-MiniLM-L6-v2)."
        )
        status["warnings"].append(warn)
        logger.warning(warn)

    return status


def get_llm(model_override: Optional[str] = None) -> ResilientChatOpenAI:
    """
    Initializes a production-grade OpenAI-compatible chat model routed through OpenRouter
    with tenacity exponential backoff for rate-limit protection.
    """
    validate_environment(strict=False)

    target_model = model_override or config.LLM_MODEL
    logger.info("Initializing Orchestrator LLM: %s via %s", target_model, config.OPENAI_BASE_URL)

    extra_headers = {
        "HTTP-Referer": "https://codefest.sliit.lk",
        "X-Title": "Ashen Era Chief Archivist (SLIIT Codefest 2026)",
    }

    llm_kwargs = {
        "model": target_model,
        "openai_api_key": config.OPENAI_API_KEY or "dummy-key",
        "openai_api_base": config.OPENAI_BASE_URL,
        "temperature": config.LLM_TEMPERATURE,
        "default_headers": extra_headers,
        "max_retries": 0,  # Retries handled by tenacity
        "timeout": 120,
    }
    if config.LLM_MAX_TOKENS:
        llm_kwargs["max_tokens"] = config.LLM_MAX_TOKENS

    return ResilientChatOpenAI(**llm_kwargs)


def get_embedding_model() -> Embeddings:
    """
    Initializes the embedding model:
    - If provider is 'openrouter': uses Voyage AI (voyage-4-large) via OpenRouter API.
    - If provider is 'voyage' and VOYAGE_API_KEY is present: uses direct Voyage AI client.
    - Otherwise: returns local zero-cost ONNX embeddings (all-MiniLM-L6-v2).
    """
    if config.EMBEDDING_PROVIDER == "openrouter":
        logger.info("Initializing Voyage Embeddings via OpenRouter (model: %s)", config.EMBEDDING_MODEL)
        try:
            from langchain_openai import OpenAIEmbeddings
            base_emb = OpenAIEmbeddings(
                model=config.EMBEDDING_MODEL,
                openai_api_base=config.OPENAI_BASE_URL,
                openai_api_key=config.OPENAI_API_KEY,
                check_embedding_ctx_length=False,
            )
            return ResilientEmbeddingsWrapper(base_emb)
        except Exception as e:
            logger.error("Failed to initialize OpenRouter Voyage embeddings: %s. Falling back to local.", str(e))

    voyage_key = config.VOYAGE_API_KEY or config.EMBEDDING_API_KEY
    if config.EMBEDDING_PROVIDER == "voyage" and voyage_key:
        logger.info("Initializing direct Voyage AI Embeddings (model: %s)", config.EMBEDDING_MODEL)
        try:
            return VoyageEmbeddingsWrapper(
                api_key=voyage_key,
                model=config.EMBEDDING_MODEL,
            )
        except Exception as e:
            logger.error("Failed to initialize Voyage AI embeddings: %s. Falling back to local.", str(e))

    logger.info("Using local zero-cost ONNX embeddings (all-MiniLM-L6-v2).")
    return ResilientEmbeddingsWrapper(LocalChromaEmbeddings())
