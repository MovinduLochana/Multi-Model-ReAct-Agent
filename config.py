"""
Configuration Module for Ashen Era Lore Master Agent.

Centralizes environment variables, API endpoints, ChromaDB persistence paths,
Chroma Cloud integration, and ingestion targets. Supports easy switching between
OpenAI, OpenRouter, Voyage AI, and local embeddings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base project directory (d:\Hackthon\codefest\AI\code)
BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = BASE_DIR.parent

# Load .env file from code folder or workspace root if present
load_dotenv(BASE_DIR / ".env")
load_dotenv(WORKSPACE_ROOT / ".env")

# LLM Configurations (OpenRouter / OpenAI)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "nvidia/nemotron-3.5-lightning:free")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))

# Vision-Language Model Configuration (Free VLM on OpenRouter, or gpt-4o-mini / Claude Sonnet)
VISION_MODEL = os.getenv("VISION_MODEL", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free")

# System Tesseract OCR Command Path (if installed as a binary, e.g. C:\Program Files\Tesseract-OCR\tesseract.exe)
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "")

# Embeddings Configurations
# EMBEDDING_PROVIDER can be 'local' (free ONNX, no API key needed) or 'openai' / 'voyage'
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").lower()
EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY", "")
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# ChromaDB Configurations (Local persistence vs Chroma Cloud)
CHROMA_HOST = os.getenv("CHROMA_HOST", "")
CHROMA_API_KEY = os.getenv("CHROMA_API_KEY", "")
CHROMA_TENANT = os.getenv("CHROMA_TENANT", "")
CHROMA_DATABASE = os.getenv("CHROMA_DATABASE", "default_database")
CHROMA_PERSIST_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", str(BASE_DIR / "chroma_db"))).resolve()
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "ashen_lore")

# Ingestion Directories: checks wiki, ephemera, chronicles, codex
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

# Image Directories containing plates, portraits, heraldry, and landscapes
DEFAULT_IMAGE_DIRS = [
    BASE_DIR / "data" / "images",
    WORKSPACE_ROOT / "data" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "wiki" / "images",
    WORKSPACE_ROOT / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "codex" / "images",
]

# Chunking Parameters
CHUNK_SIZE_TOKENS = int(os.getenv("CHUNK_SIZE_TOKENS", "500"))
CHUNK_OVERLAP_TOKENS = int(os.getenv("CHUNK_OVERLAP_TOKENS", "50"))

# Agent Loop Limit
MAX_AGENT_ITERATIONS = int(os.getenv("MAX_AGENT_ITERATIONS", "5"))


def is_chroma_cloud() -> bool:
    """Returns True if Chroma Cloud credentials are fully configured."""
    return bool(
        CHROMA_HOST
        and CHROMA_API_KEY
        and CHROMA_API_KEY != "YOUR_API_KEY"
    )
