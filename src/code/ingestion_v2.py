"""
Advanced Data Ingestion Module (Phase 2) for Ashen Era Lore Master.

Supports multi-format parsing (.md, .txt, .docx, and clean .pdf) across chronicles/,
codex/, wiki/, and ephemera/ folders. Implements intelligent deduplication (prioritizing
.pdf over .docx when duplicates exist) and captures comprehensive metadata for every chunk.
"""

import os
import sys
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pymupdf  # PyMuPDF for high-speed PDF text extraction
import docx     # python-docx for DOCX text & table extraction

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
logger = logging.getLogger("IngestionV2")


def extract_text_from_pdf(file_path: Path) -> str:
    """Extracts text from all readable pages of a PDF document using PyMuPDF."""
    text_chunks: List[str] = []
    try:
        doc = pymupdf.open(str(file_path))
        for page_idx in range(len(doc)):
            page_text = doc[page_idx].get_text("text")
            if page_text and page_text.strip():
                text_chunks.append(page_text.strip())
        doc.close()
    except Exception as e:
        logger.warning("Failed to extract text from PDF %s: %s", file_path.name, str(e))
    return "\n\n".join(text_chunks)


def extract_text_from_docx(file_path: Path) -> str:
    """Extracts text paragraphs and tabular contents from a DOCX file."""
    text_lines: List[str] = []
    try:
        doc = docx.Document(str(file_path))
        for p in doc.paragraphs:
            stripped = p.text.strip()
            if stripped:
                text_lines.append(stripped)

        # Include structured table content
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    text_lines.append(" | ".join(cells))
    except Exception as e:
        logger.warning("Failed to extract text from DOCX %s: %s", file_path.name, str(e))
    return "\n\n".join(text_lines)


def extract_text_from_plain(file_path: Path) -> str:
    """Extracts text from .md and .txt files with multi-encoding fallback."""
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            with open(file_path, "r", encoding=enc) as fp:
                return fp.read()
        except UnicodeDecodeError:
            continue
        except Exception as e:
            logger.warning("Failed reading %s: %s", file_path.name, str(e))
            break
    return ""


def determine_category(file_path: Path) -> str:
    """Infers category based on parent folders or filename clues."""
    path_lower = str(file_path).lower().replace("\\", "/")
    if "/chronicles" in path_lower or "chronicle" in file_path.name.lower():
        return "chronicles"
    elif "/codex" in path_lower or "codex" in file_path.name.lower() or "annals" in file_path.name.lower():
        return "codex"
    elif "/wiki" in path_lower:
        return "wiki"
    elif "/ephemera" in path_lower:
        return "ephemera"
    return "general"


def discover_and_deduplicate_files(directories: Optional[List[Path]] = None) -> List[Path]:
    """
    Scans directories for .pdf, .docx, .md, and .txt files.
    Deduplication Rule: When the same document exists as both .pdf and .docx in the same
    logical folder, select ONLY the .pdf to prevent duplicate content in the vector DB.
    """
    if directories is None:
        directories = config.DEFAULT_DATA_DIRS

    all_found_files: List[Path] = []
    for d in directories:
        p = Path(d).resolve()
        if p.exists() and p.is_dir():
            logger.info("Scanning for documents in: %s", p)
            for pattern in ("*.pdf", "*.docx", "*.md", "*.txt"):
                all_found_files.extend(list(p.rglob(pattern)))

    # Deduplicate: if both stem.pdf and stem.docx exist, choose only stem.pdf
    # Key files by (parent_folder_name, stem)
    file_map: Dict[Tuple[str, str], Dict[str, Path]] = {}

    for f in all_found_files:
        parent_name = f.parent.name.lower()
        # Normalize stem by removing trailing extension variants like .scan
        clean_stem = f.stem.lower()
        key = (parent_name, clean_stem)
        ext = f.suffix.lower()

        if key not in file_map:
            file_map[key] = {}
        file_map[key][ext] = f

    selected_files: List[Path] = []
    for (folder, stem), variants in file_map.items():
        if ".pdf" in variants and ".docx" in variants:
            # Explicit rule: choose only .pdf when both .docx and .pdf exist
            selected_files.append(variants[".pdf"])
            logger.debug("Deduplication: Selected %s over .docx version in %s", variants[".pdf"].name, folder)
        else:
            # If no conflict between pdf and docx, take whichever format exists
            for ext, file_path in variants.items():
                selected_files.append(file_path)

    # Ensure uniqueness across full resolved paths
    unique_paths: List[Path] = []
    seen = set()
    for f in selected_files:
        canonical = str(f.resolve())
        if canonical not in seen:
            seen.add(canonical)
            unique_paths.append(f)

    logger.info("Total unique deduplicated files selected: %d", len(unique_paths))
    return unique_paths


def load_documents(directories: Optional[List[Path]] = None) -> List[Document]:
    """Loads all deduplicated documents across the archive with strict metadata."""
    files = discover_and_deduplicate_files(directories)
    documents: List[Document] = []

    for file_path in files:
        ext = file_path.suffix.lower()
        content = ""

        if ext == ".pdf":
            content = extract_text_from_pdf(file_path)
        elif ext == ".docx":
            content = extract_text_from_docx(file_path)
        elif ext in (".md", ".txt"):
            content = extract_text_from_plain(file_path)

        if not content or not content.strip():
            logger.debug("Skipping empty or image-only file: %s", file_path.name)
            continue

        category = determine_category(file_path)
        metadata = {
            "source_file": file_path.name,
            "filename": file_path.name,  # Backward compatibility
            "category": category,
            "source": str(file_path.resolve()),
            "extension": ext,
        }

        documents.append(Document(page_content=content, metadata=metadata))

    logger.info("Successfully loaded %d parsed documents ready for chunking.", len(documents))
    return documents


def chunk_documents_v2(
    documents: List[Document],
    chunk_size: int = config.CHUNK_SIZE_TOKENS,
    chunk_overlap: int = config.CHUNK_OVERLAP_TOKENS,
) -> List[Document]:
    """
    Splits documents into overlapping ~500 token segments with rich metadata.
    """
    logger.info(
        "Splitting %d documents into ~%d token chunks (overlap: %d)...",
        len(documents),
        chunk_size,
        chunk_overlap,
    )

    text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_chunks: List[Document] = []

    for doc in documents:
        doc_chunks = text_splitter.split_documents([doc])
        total_chunks = len(doc_chunks)

        for idx, chunk in enumerate(doc_chunks):
            chunk.metadata["chunk_index"] = idx
            chunk.metadata["total_chunks"] = total_chunks
            # Ensure source_file and category are strictly present
            chunk.metadata["source_file"] = doc.metadata.get("source_file", doc.metadata.get("filename"))
            chunk.metadata["category"] = doc.metadata.get("category", "general")
            all_chunks.append(chunk)

    logger.info("Total generated chunks: %d from %d documents.", len(all_chunks), len(documents))
    return all_chunks


def ingest_v2(
    reset: bool = False,
    batch_size: int = 100,
    custom_dirs: Optional[List[str]] = None,
) -> int:
    """Executes the Phase 2 advanced ingestion pipeline."""
    target_dirs = [Path(d) for d in custom_dirs] if custom_dirs else None
    documents = load_documents(target_dirs)
    if not documents:
        logger.error("No valid documents found. Ingestion aborted.")
        return 0

    chunks = chunk_documents_v2(documents)

    vector_store = get_chroma_vector_store(reset=reset)

    total_chunks = len(chunks)
    total_batches = (total_chunks + batch_size - 1) // batch_size
    logger.info("Ingesting %d chunks into ChromaDB in %d batches...", total_chunks, total_batches)

    for i in range(0, total_chunks, batch_size):
        batch = chunks[i : i + batch_size]
        curr_batch = (i // batch_size) + 1
        logger.info("Ingesting batch %d/%d (%d chunks)...", curr_batch, total_batches, len(batch))
        vector_store.add_documents(documents=batch)

    logger.info(
        "Phase 2 Ingestion successfully completed! All documents, chronicles, and codexes are indexed."
    )
    return total_chunks


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Phase 2 Advanced Data Ingestion (PDF, DOCX, MD, TXT)")
    parser.add_argument("--reset", action="store_true", help="Reset ChromaDB collection before ingestion")
    parser.add_argument("--batch-size", type=int, default=100, help="Batch size for vector ingestion")
    parser.add_argument("--dir", action="append", dest="dirs", help="Custom directory to ingest")

    args = parser.parse_args()
    try:
        count = ingest_v2(reset=args.reset, batch_size=args.batch_size, custom_dirs=args.dirs)
        print(f"\n[DONE] Ingestion V2 completed successfully. Total indexed chunks: {count}")
    except Exception as err:
        print(f"\n[ERROR] Ingestion V2 failed: {err}", file=sys.stderr)
        sys.exit(1)
