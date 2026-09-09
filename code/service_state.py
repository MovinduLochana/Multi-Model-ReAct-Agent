"""
Service State Manager for Ashen Era Lore Master.

Allows dynamic runtime switching between Cloud and Local services:
- Vector Database: Chroma Cloud (api.trychroma.com) vs Local ChromaDB (./chroma_db)
- Embeddings: Voyage AI (voyage-4-large, 1024d) vs Local ONNX (all-MiniLM-L6-v2, 384d)
- Knowledge Graph: Neo4j Aura vs Local NetworkX (JSON)

LLM and Vision remain permanently online (OpenRouter) as per architectural requirements.
"""

import logging
from typing import Any, Dict, Literal

import config

logger = logging.getLogger("ServiceState")

ServiceMode = Literal["cloud", "local"]

# In-memory service state (defaults initialized based on config)
_INITIAL_VECTOR = "cloud" if config.is_chroma_cloud() else "local"
_INITIAL_EMB = "cloud" if config.EMBEDDING_PROVIDER in ("openrouter", "voyage") else "local"
_INITIAL_KG = "cloud" if (config.NEO4J_URI and config.NEO4J_PASSWORD) else "local"

_STATE: Dict[str, str] = {
    "vector_db": _INITIAL_VECTOR,
    "embeddings": _INITIAL_EMB,
    "knowledge_graph": _INITIAL_KG,
}


def get_master_mode() -> str:
    """Computes master mode based on individual service selections."""
    modes = {_STATE["vector_db"], _STATE["embeddings"], _STATE["knowledge_graph"]}
    if len(modes) == 1:
        return modes.pop()
    return "custom"


def get_service_mode(service_name: str) -> str:
    """Returns the active mode ('cloud' or 'local') for a specific service."""
    return _STATE.get(service_name, "cloud")


def get_service_state() -> Dict[str, Any]:
    """Returns a comprehensive diagnostic dictionary of active services and details."""
    master = get_master_mode()
    return {
        "master_mode": master,
        "services": {
            "vector_db": {
                "active_mode": _STATE["vector_db"],
                "cloud_target": f"Chroma Cloud ({config.CHROMA_HOST} / {config.CHROMA_DATABASE})",
                "local_target": f"Local ChromaDB ({config.CHROMA_PERSIST_DIR.name})",
                "cloud_available": config.is_chroma_cloud(),
                "local_available": config.CHROMA_PERSIST_DIR.exists(),
            },
            "embeddings": {
                "active_mode": _STATE["embeddings"],
                "cloud_target": f"Voyage AI ({config.EMBEDDING_MODEL}, 1024-dim)",
                "local_target": "Local ONNX (all-MiniLM-L6-v2, 384-dim)",
                "cloud_available": bool(config.OPENAI_API_KEY or config.VOYAGE_API_KEY),
                "local_available": True,
            },
            "knowledge_graph": {
                "active_mode": _STATE["knowledge_graph"],
                "cloud_target": f"Neo4j Aura ({config.NEO4J_URI.split('@')[-1] if '@' in config.NEO4J_URI else config.NEO4J_URI})",
                "local_target": "Local NetworkX (ashen_knowledge_graph.json)",
                "cloud_available": bool(config.NEO4J_URI and config.NEO4J_PASSWORD),
                "local_available": config.KG_PERSIST_PATH.exists(),
            },
            "llm": {
                "active_mode": "cloud",
                "target": f"OpenRouter ({config.LLM_MODEL})",
                "fixed": True,
                "note": "LLM remains strictly online per system configuration",
            },
        },
    }


def set_master_mode(mode: ServiceMode) -> Dict[str, Any]:
    """Switches all configurable services simultaneously to either 'cloud' or 'local'."""
    if mode not in ("cloud", "local"):
        raise ValueError(f"Invalid mode: {mode}. Must be 'cloud' or 'local'.")

    _STATE["vector_db"] = mode
    _STATE["embeddings"] = mode
    _STATE["knowledge_graph"] = mode
    logger.info("Master service mode switched to: %s", mode)
    return get_service_state()


def set_service_mode(
    service: str,
    mode: ServiceMode,
    auto_sync_embeddings: bool = True,
) -> Dict[str, Any]:
    """
    Updates an individual service's mode ('cloud' or 'local').
    If vector_db is modified and auto_sync_embeddings is True, automatically syncs
    the embeddings provider to maintain vector dimension alignment (1024d vs 384d).
    """
    if mode not in ("cloud", "local"):
        raise ValueError(f"Invalid mode: {mode}. Must be 'cloud' or 'local'.")

    if service not in _STATE:
        raise ValueError(f"Unknown service: {service}. Allowed: {list(_STATE.keys())}")

    _STATE[service] = mode
    logger.info("Service '%s' switched to: %s", service, mode)

    # Prevent dimension mismatch if user switched vector store
    if service == "vector_db" and auto_sync_embeddings:
        _STATE["embeddings"] = mode
        logger.info("Auto-synced 'embeddings' to '%s' to match vector store dimensions.", mode)

    return get_service_state()
