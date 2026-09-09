"""
Data Ingestion Module for the Ashen Era Archive.

Loads .md and .txt files from local directories, extracts metadata,
splits content into ~500 token overlapping chunks, embeds them using either
zero-cost local ONNX embeddings or external API embeddings, and persists
them into ChromaDB (Local or Chroma Cloud).
"""

import os
import sys
import logging
from pathlib import Path
from typing import List, Optional

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

import config
from vector_client import get_chroma_vector_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("Ingestion")


def load_documents_from_directories(directories: Optional[List[Path]] = None) -> List[Document]:
    """
    Scans directories for .md and .txt files and returns LangChain Document objects
    with metadata including filename, filepath, and category.
    """
    if directories is None:
        directories = config.DEFAULT_DATA_DIRS

    raw_docs: List[Document] = []
    discovered_files: List[Path] = []

    for directory in directories:
        target_dir = Path(directory).resolve()
        if not target_dir.exists() or not target_dir.is_dir():
            logger.debug("Directory not found or inaccessible: %s", target_dir)
            continue

        logger.info("Scanning for .md and .txt files in: %s", target_dir)
        for ext in ("*.md", "*.txt"):
            found = list(target_dir.rglob(ext))
            discovered_files.extend(found)

    # Deduplicate while preserving order
    unique_files: List[Path] = []
    seen = set()
    for f in discovered_files:
        canonical = str(f.resolve())
        if canonical not in seen:
            seen.add(canonical)
            unique_files.append(f)

    if not unique_files:
        logger.warning("No .md or .txt files found across configured search paths.")
        return raw_docs

    logger.info("Found %d unique document files to ingest.", len(unique_files))

    for file_path in unique_files:
        content = None
        for encoding in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                with open(file_path, "r", encoding=encoding) as fp:
                    content = fp.read()
                break
            except UnicodeDecodeError:
                continue
            except Exception as e:
                logger.error("Error reading file %s: %s", file_path.name, str(e))
                break

        if content is None or not content.strip():
            logger.warning("Skipping empty or unreadable file: %s", file_path.name)
            continue

        category = "wiki" if "wiki" in str(file_path).lower() else "ephemera"
        metadata = {
            "source": str(file_path),
            "filename": file_path.name,
            "category": category,
            "file_stem": file_path.stem,
        }

        raw_docs.append(Document(page_content=content, metadata=metadata))

    logger.info("Successfully loaded %d raw documents.", len(raw_docs))
    return raw_docs


def chunk_documents(
    documents: List[Document],
    chunk_size: int = config.CHUNK_SIZE_TOKENS,
    chunk_overlap: int = config.CHUNK_OVERLAP_TOKENS,
) -> List[Document]:
    """
    Chunks text documents into overlapping token-sized segments (~500 tokens).
    Uses tiktoken encoder to guarantee token count accuracy for LLM retrieval.
    """
    logger.info(
        "Splitting documents into chunks (~%d tokens with %d token overlap)...",
        chunk_size,
        chunk_overlap,
    )

    text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks = text_splitter.split_documents(documents)

    for idx, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = idx

    logger.info("Created %d chunks from %d raw documents.", len(chunks), len(documents))
    return chunks


def ingest_to_chroma(
    chunks: List[Document],
    reset_collection: bool = False,
    batch_size: int = 100,
) -> Optional[Chroma]:
    """
    Embeds document chunks and stores them in ChromaDB (Cloud or Local).
    """
    if not chunks:
        logger.warning("No chunks provided to ingest.")
        return None

    try:
        vector_store = get_chroma_vector_store(reset=reset_collection)

        logger.info("Ingesting %d chunks in batches of %d...", len(chunks), batch_size)
        total_batches = (len(chunks) + batch_size - 1) // batch_size

        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            current_batch = (i // batch_size) + 1
            logger.info("Processing batch %d/%d (%d chunks)...", current_batch, total_batches, len(batch))
            vector_store.add_documents(documents=batch)

        logger.info("Ingestion successfully completed into ChromaDB collection '%s'!", config.CHROMA_COLLECTION_NAME)
        return vector_store

    except Exception as e:
        logger.error("Failed to ingest documents into ChromaDB: %s", str(e), exc_info=True)
        raise


def run_ingestion(reset: bool = False, custom_dirs: Optional[List[str]] = None) -> int:
    """CLI / programmatic entry point for data ingestion."""
    target_dirs = [Path(d) for d in custom_dirs] if custom_dirs else None
    documents = load_documents_from_directories(target_dirs)
    if not documents:
        logger.error("No valid documents found. Ingestion aborted.")
        return 0

    chunks = chunk_documents(documents)
    ingest_to_chroma(chunks, reset_collection=reset)
    return len(chunks)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Ingest Ashen Era documents into ChromaDB.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe existing collection before ingestion.",
    )
    parser.add_argument(
        "--dir",
        action="append",
        dest="dirs",
        help="Specify one or more custom directories to search for .md and .txt files.",
    )

    args = parser.parse_args()
    try:
        total_chunks = run_ingestion(reset=args.reset, custom_dirs=args.dirs)
        print(f"\n[DONE] Ingestion completed. Total chunks indexed: {total_chunks}")
    except Exception as err:
        print(f"\n[ERROR] Ingestion failed: {err}", file=sys.stderr)
        sys.exit(1)
