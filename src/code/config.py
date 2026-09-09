"""
Configuration Module for Ashen Era Lore Master Agent (Phase 4 Production).

Centralizes environment variables, API endpoints, ChromaDB local persistence,
Voyage AI embeddings, Knowledge Graph paths, OpenRouter production LLM/VLM,
and multi-source ingestion targets.
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger("Config")

# Base project directory (d:\Hackthon\codefest\AI\code)
BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = BASE_DIR.parent

# Load .env file from code folder or workspace root
load_dotenv(BASE_DIR / ".env")
load_dotenv(WORKSPACE_ROOT / ".env")

# ---------------------------------------------------------------------------
# LLM / Orchestrator Configuration (OpenRouter Production Grade)
# ---------------------------------------------------------------------------
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1").strip()

# Target production models: 'anthropic/claude-3.5-sonnet' or 'openai/gpt-4o'
# Default fallback to configured model in .env or Claude 3.5 Sonnet
LLM_MODEL = os.getenv("LLM_MODEL", "anthropic/claude-3.5-sonnet").strip()
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
LLM_MAX_TOKENS_RAW = os.getenv("LLM_MAX_TOKENS", "").strip()
LLM_MAX_TOKENS = int(LLM_MAX_TOKENS_RAW) if LLM_MAX_TOKENS_RAW.isdigit() and int(LLM_MAX_TOKENS_RAW) > 0 else None

# Vision-Language Model Configuration
VISION_MODEL = os.getenv("VISION_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free").strip()

# ---------------------------------------------------------------------------
# Embeddings Configurations (Voyage AI / Local ONNX)
# ---------------------------------------------------------------------------
# Embeddings Configurations (OpenRouter Voyage-4-large / Direct Voyage AI / Local ONNX)
# ---------------------------------------------------------------------------
# Provider: 'openrouter' (Voyage-4-large via OpenRouter), 'voyage' (direct Voyage API), or 'local' (ONNX all-MiniLM-L6-v2)
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "openrouter").lower().strip()
VOYAGE_API_KEY = os.getenv("VOYAGE_API_KEY", "").strip()
EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY", VOYAGE_API_KEY).strip()
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", OPENAI_BASE_URL if EMBEDDING_PROVIDER == "openrouter" else "https://api.voyageai.com/v1").strip()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "voyage-4-large" if EMBEDDING_PROVIDER == "openrouter" else "voyage-large-2").strip()

# ---------------------------------------------------------------------------
# Knowledge Graph Configuration (NetworkX Local & Optional Neo4j)
# ---------------------------------------------------------------------------
KG_PERSIST_PATH = BASE_DIR / "ashen_knowledge_graph.json"
NEO4J_URI = os.getenv("NEO4J_URI", "").strip()
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j").strip()
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "").strip()

# ---------------------------------------------------------------------------
# ChromaDB Configurations (Local Persistence)
# ---------------------------------------------------------------------------
CHROMA_HOST = os.getenv("CHROMA_HOST", "").strip()
CHROMA_API_KEY = os.getenv("CHROMA_API_KEY", "").strip()
CHROMA_TENANT = os.getenv("CHROMA_TENANT", "").strip()
CHROMA_DATABASE = os.getenv("CHROMA_DATABASE", "AI_Hackathon").strip()
CHROMA_PERSIST_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", str(BASE_DIR / "chroma_db"))).resolve()
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "ashen_lore").strip()

# ---------------------------------------------------------------------------
# OCR System-level Commands
# ---------------------------------------------------------------------------
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()

# ---------------------------------------------------------------------------
# Archive Document and Image Directories
# ---------------------------------------------------------------------------
DEFAULT_DATA_DIRS = [
    BASE_DIR / "data" / "wiki",
    BASE_DIR / "data" / "ephemera",
    BASE_DIR / "data" / "chronicles",
    BASE_DIR / "data" / "codex",
    WORKSPACE_ROOT / "data" / "wiki",
    WORKSPACE_ROOT / "data" / "ephemera",
    WORKSPACE_ROOT / "data" / "chronicles",
    WORKSPACE_ROOT / "data" / "codex",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "wiki",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "ephemera",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "chronicles",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "codex",
]

DEFAULT_IMAGE_DIRS = [
    BASE_DIR / "data" / "images",
    WORKSPACE_ROOT / "data" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "wiki" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "codex" / "images",
]

# Chunking & Search Limits
CHUNK_SIZE_TOKENS = int(os.getenv("CHUNK_SIZE_TOKENS", "500"))
CHUNK_OVERLAP_TOKENS = int(os.getenv("CHUNK_OVERLAP_TOKENS", "50"))
MAX_AGENT_ITERATIONS = int(os.getenv("MAX_AGENT_ITERATIONS", "15"))


def is_chroma_cloud() -> bool:
    """Returns True if Chroma Cloud credentials are fully configured."""
    return bool(
        CHROMA_HOST
        and CHROMA_API_KEY
        and CHROMA_API_KEY != "YOUR_API_KEY"
    )


def validate_production_config() -> dict:
    """
    Validates mandatory keys and settings for production deployment.
    Returns status dictionary with warnings and errors.
    """
    issues = {"errors": [], "warnings": []}

    if not OPENAI_API_KEY:
        issues["errors"].append(
            "OPENAI_API_KEY is missing. Required for LLM reasoning and Vision analysis."
        )

    if EMBEDDING_PROVIDER == "voyage" and not VOYAGE_API_KEY and not EMBEDDING_API_KEY:
        issues["warnings"].append(
            "EMBEDDING_PROVIDER is set to 'voyage' but VOYAGE_API_KEY is empty. "
            "System will gracefully fallback to local zero-cost ONNX embeddings."
        )

    if not CHROMA_PERSIST_DIR.exists():
        issues["warnings"].append(
            f"ChromaDB persistence directory '{CHROMA_PERSIST_DIR}' does not exist yet. Run ingestion first."
        )

    return issues
