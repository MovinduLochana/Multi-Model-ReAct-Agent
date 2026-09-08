"""
Vector Client & Embeddings Factory for Ashen Era Lore Master.

Handles initialization of embeddings (supporting zero-cost local ONNX embeddings
as well as OpenAI/Voyage endpoints) and manages connections to either Chroma Cloud
or local persistent ChromaDB.
"""

import logging
from typing import List, Optional
import chromadb
from langchain_core.embeddings import Embeddings
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

import config

logger = logging.getLogger("VectorClient")


class LocalChromaEmbeddings(Embeddings):
    """
    Zero-cost, local ONNX-based embedding model (all-MiniLM-L6-v2) powered by ChromaDB.
    Requires no API keys, no internet connection after initial download, and no credit card.
    """

    def __init__(self):
        import chromadb.utils.embedding_functions as ef
        self._ef = ef.DefaultEmbeddingFunction()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._ef(texts)

    def embed_query(self, text: str) -> List[float]:
        return self._ef([text])[0]


from api_utils import api_retry_policy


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


def get_embedding_function() -> Embeddings:
    """
    Returns the configured embedding instance wrapped with retry resilience.
    Defaults to local zero-cost ONNX embeddings if provider is 'local'
    or if no external API key is provided.
    """
    if config.EMBEDDING_PROVIDER == "local" or not config.EMBEDDING_API_KEY:
        logger.info("Using zero-cost local ONNX embeddings (all-MiniLM-L6-v2).")
        raw_emb = LocalChromaEmbeddings()
    else:
        logger.info(
            "Using API embeddings: model='%s', endpoint='%s'",
            config.EMBEDDING_MODEL,
            config.EMBEDDING_BASE_URL,
        )
        raw_emb = OpenAIEmbeddings(
            model=config.EMBEDDING_MODEL,
            api_key=config.EMBEDDING_API_KEY,
            base_url=config.EMBEDDING_BASE_URL,
            check_embedding_ctx_length=False,
        )
    return ResilientEmbeddingsWrapper(raw_emb)


def get_chroma_vector_store(reset: bool = False) -> Chroma:
    """
    Initializes and returns a Chroma vector store instance.
    Connects to Chroma Cloud if credentials are valid; otherwise falls back to local storage.
    """
    embeddings = get_embedding_function()

    if config.is_chroma_cloud():
        logger.info(
            "Connecting to Chroma Cloud (Host: %s, Tenant: %s, Database: %s)...",
            config.CHROMA_HOST,
            config.CHROMA_TENANT,
            config.CHROMA_DATABASE,
        )
        try:
            cloud_client = chromadb.CloudClient(
                tenant=config.CHROMA_TENANT,
                database=config.CHROMA_DATABASE,
                api_key=config.CHROMA_API_KEY,
                cloud_host=config.CHROMA_HOST,
            )

            if reset:
                try:
                    cloud_client.delete_collection(name=config.CHROMA_COLLECTION_NAME)
                    logger.info("Reset cloud collection: '%s'", config.CHROMA_COLLECTION_NAME)
                except Exception:
                    pass

            return Chroma(
                client=cloud_client,
                collection_name=config.CHROMA_COLLECTION_NAME,
                embedding_function=embeddings,
            )
        except Exception as e:
            logger.error("Failed to connect to Chroma Cloud: %s. Falling back to local DB.", str(e))

    # Local ChromaDB fallback
    persist_dir = str(config.CHROMA_PERSIST_DIR)
    logger.info("Using local ChromaDB persistence at: %s", persist_dir)

    if reset:
        try:
            temp_store = Chroma(
                collection_name=config.CHROMA_COLLECTION_NAME,
                embedding_function=embeddings,
                persist_directory=persist_dir,
            )
            temp_store.delete_collection()
            logger.info("Reset local collection: '%s'", config.CHROMA_COLLECTION_NAME)
        except Exception:
            pass

    return Chroma(
        collection_name=config.CHROMA_COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=persist_dir,
    )
