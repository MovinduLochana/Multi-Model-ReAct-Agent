"""
Multimodal Ingestion Pipeline (Phase 3) for Ashen Era Lore Master.

Upgrades:
1. OCR Pipeline for '.scan.pdf' documents using pdf2image and pytesseract
   (with resilient fallbacks to PyMuPDF pixmaps and VLM OCR).
2. Image Pre-processing & Summarization: loops through plates, heraldry, portraits,
   and landscapes, generates rich visual descriptions via VLM, and indexes them into ChromaDB.
3. Rigorous metadata tagging: 'file_type: scan', 'type: visual_description', 'source_file'.
"""

import os
import re
import sys
import logging
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pymupdf
import docx
from PIL import Image

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    from pdf2image import convert_from_path
except ImportError:
    convert_from_path = None

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma

import config
from vector_client import get_chroma_vector_store
from vision_utils import describe_lore_image, ocr_image_with_vlm

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("IngestionV3")

# Configure tesseract binary path if specified in environment
if pytesseract and config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD


def clean_ocr_text(raw_text: str) -> str:
    """
    Cleans raw OCR output by stripping unprintable control characters,
    re-joining hyphenated line breaks, and collapsing excessive whitespace.
    """
    if not raw_text:
        return ""

    # Normalize line endings
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove non-printable control characters preserving formatting
    text = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")

    # Rejoin words broken across line breaks (e.g., "infor-\nmation" -> "information")
    text = re.sub(r"(\w+)-\n\s*(\w+)", r"\1\2", text)

    # Collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Collapse internal spaces
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


def convert_pdf_to_images(file_path: Path) -> List[Image.Image]:
    """
    Converts PDF pages to PIL Images using pdf2image.
    Falls back gracefully to PyMuPDF pixmap rendering if poppler is absent.
    """
    images: List[Image.Image] = []

    # Attempt pdf2image first
    if convert_from_path is not None:
        try:
            images = convert_from_path(str(file_path))
            if images:
                return images
        except Exception as e:
            logger.debug("pdf2image unavailable or poppler missing: %s. Using PyMuPDF fallback.", e)

    # Resilient PyMuPDF fallback
    try:
        doc = pymupdf.open(str(file_path))
        for page in doc:
            pix = page.get_pixmap(dpi=150)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            images.append(img)
        doc.close()
    except Exception as e:
        logger.error("Failed rendering PDF pages for %s: %s", file_path.name, e)

    return images


OCR_CACHE_FILE = config.BASE_DIR / "scanned_ocr_cache.json"


def load_ocr_cache() -> Dict[str, str]:
    if OCR_CACHE_FILE.exists():
        try:
            import json
            with open(OCR_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_ocr_cache(cache: Dict[str, str]):
    try:
        import json
        with open(OCR_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def ocr_scanned_pdf(file_path: Path) -> str:
    """
    Extracts text from a scanned PDF (.scan.pdf).
    Checks local OCR cache first. Tries pytesseract.image_to_string,
    and falls back to VLM multimodal OCR if Tesseract is not installed or returns empty.
    """
    cache = load_ocr_cache()
    if file_path.name in cache:
        logger.debug("OCR cache hit for %s", file_path.name)
        return cache[file_path.name]

    logger.info("Running OCR on scanned PDF: %s", file_path.name)
    page_images = convert_pdf_to_images(file_path)

    if not page_images:
        logger.warning("No pages rendered for scanned PDF: %s", file_path.name)
        return ""

    extracted_pages: List[str] = []

    for idx, img in enumerate(page_images, 1):
        page_text = ""

        # 1. Try pytesseract if available and configured
        if pytesseract is not None:
            try:
                page_text = pytesseract.image_to_string(img)
            except Exception as te:
                logger.debug("Tesseract OCR exception on page %d of %s: %s", idx, file_path.name, te)

        # 2. Resilient VLM fallback if Tesseract extracted nothing
        if not page_text or not page_text.strip():
            try:
                logger.info("Using VLM OCR fallback for page %d of %s...", idx, file_path.name)
                page_text = ocr_image_with_vlm(img)
            except Exception as ve:
                logger.warning("VLM OCR failed on page %d of %s: %s", idx, file_path.name, ve)

        cleaned = clean_ocr_text(page_text)
        if cleaned:
            extracted_pages.append(cleaned)
        else:
            logger.debug("Page %d of %s was blank or unreadable.", idx, file_path.name)

    full_text = "\n\n".join(extracted_pages)
    if full_text.strip():
        cache[file_path.name] = full_text
        save_ocr_cache(cache)
    return full_text


def extract_standard_text(file_path: Path) -> str:
    """Extracts text from clean .pdf, .docx, .md, and .txt files."""
    ext = file_path.suffix.lower()

    if ext == ".pdf":
        text_chunks = []
        try:
            doc = pymupdf.open(str(file_path))
            for page in doc:
                t = page.get_text("text")
                if t and t.strip():
                    text_chunks.append(t.strip())
            doc.close()
            return "\n\n".join(text_chunks)
        except Exception as e:
            logger.warning("Failed reading PDF %s: %s", file_path.name, e)
            return ""

    elif ext == ".docx":
        lines = []
        try:
            doc = docx.Document(str(file_path))
            for p in doc.paragraphs:
                if p.text.strip():
                    lines.append(p.text.strip())
            for t in doc.tables:
                for row in t.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        lines.append(" | ".join(cells))
            return "\n\n".join(lines)
        except Exception as e:
            logger.warning("Failed reading DOCX %s: %s", file_path.name, e)
            return ""

    elif ext in (".md", ".txt"):
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                with open(file_path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
            except Exception as e:
                logger.warning("Failed reading text file %s: %s", file_path.name, e)
                break
    return ""


def load_all_text_documents() -> List[Document]:
    """
    Discovers, deduplicates, and loads all documents across the archive,
    including standard text documents and .scan.pdf OCR documents.
    """
    all_files: List[Path] = []
    for d in config.DEFAULT_DATA_DIRS:
        p = Path(d).resolve()
        if p.exists() and p.is_dir():
            for pat in ("*.pdf", "*.docx", "*.md", "*.txt"):
                all_files.extend(list(p.rglob(pat)))

    # Deduplicate: if both .pdf and .docx exist for the same stem, keep only .pdf
    file_map: Dict[Tuple[str, str], Dict[str, Path]] = {}
    for f in all_files:
        key = (f.parent.name.lower(), f.stem.lower())
        ext = f.suffix.lower()
        if key not in file_map:
            file_map[key] = {}
        file_map[key][ext] = f

    selected_files: List[Path] = []
    for (folder, stem), variants in file_map.items():
        if ".pdf" in variants and ".docx" in variants:
            selected_files.append(variants[".pdf"])
        else:
            for ext, path in variants.items():
                selected_files.append(path)

    # Unique list
    unique_paths: List[Path] = []
    seen = set()
    for f in selected_files:
        canonical = str(f.resolve())
        if canonical not in seen:
            seen.add(canonical)
            unique_paths.append(f)

    documents: List[Document] = []
    logger.info("Processing %d unique archive documents...", len(unique_paths))

    for file_path in unique_paths:
        name_lower = file_path.name.lower()
        is_scan = name_lower.endswith(".scan.pdf")

        if is_scan:
            content = ocr_scanned_pdf(file_path)
            file_type = "scan"
        else:
            content = extract_standard_text(file_path)
            file_type = "standard"

        if not content or not content.strip():
            logger.debug("Skipping empty content file: %s", file_path.name)
            continue

        category = "general"
        path_str = str(file_path).lower().replace("\\", "/")
        if "/chronicles" in path_str:
            category = "chronicles"
        elif "/codex" in path_str:
            category = "codex"
        elif "/wiki" in path_str:
            category = "wiki"
        elif "/ephemera" in path_str:
            category = "ephemera"

        doc = Document(
            page_content=content,
            metadata={
                "source_file": file_path.name,
                "filename": file_path.name,
                "category": category,
                "file_type": file_type,
                "source": str(file_path.resolve()),
            },
        )
        documents.append(doc)

    logger.info("Successfully loaded %d parsed text/OCR documents.", len(documents))
    return documents


def process_and_summarize_images() -> List[Document]:
    """
    Scans all image directories (codex/images/, wiki/images/, images/),
    generates detailed visual descriptions using the Vision API,
    and returns them as LangChain Documents ready for ChromaDB embedding.
    """
    image_files: List[Path] = []
    for d in config.DEFAULT_IMAGE_DIRS:
        p = Path(d).resolve()
        if p.exists() and p.is_dir():
            for ext in ("*.png", "*.jpg", "*.jpeg"):
                image_files.extend(list(p.rglob(ext)))

    # Deduplicate by filename
    unique_images: Dict[str, Path] = {}
    for img in image_files:
        if img.name not in unique_images:
            unique_images[img.name] = img

    logger.info("Found %d unique lore images for visual analysis.", len(unique_images))
    visual_docs: List[Document] = []

    for name, path in unique_images.items():
        try:
            description = describe_lore_image(path)
            if description and description.strip():
                content = (
                    f"Visual Plate Analysis: {name}\n"
                    f"Description: {description.strip()}"
                )
                metadata = {
                    "source_file": name,
                    "filename": name,
                    "category": "visuals",
                    "type": "visual_description",
                    "file_type": "image",
                    "source": str(path.resolve()),
                }
                visual_docs.append(Document(page_content=content, metadata=metadata))
        except Exception as e:
            logger.warning("Error generating visual description for %s: %s", name, e)

    logger.info("Successfully generated %d visual description documents.", len(visual_docs))
    return visual_docs


def ingest_v3(
    reset: bool = False,
    skip_images: bool = False,
    batch_size: int = 100,
) -> int:
    """Executes the full Phase 3 multimodal ingestion pipeline."""
    # 1. Load textual and scanned documents
    documents = load_all_text_documents()

    # 2. Pre-process and summarize images via Vision API
    if not skip_images:
        image_docs = process_and_summarize_images()
        documents.extend(image_docs)

    if not documents:
        logger.error("No documents loaded. Ingestion aborted.")
        return 0

    # 3. Chunk documents into ~500 tokens
    text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        chunk_size=config.CHUNK_SIZE_TOKENS,
        chunk_overlap=config.CHUNK_OVERLAP_TOKENS,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_chunks: List[Document] = []
    for doc in documents:
        chunks = text_splitter.split_documents([doc])
        for idx, ch in enumerate(chunks):
            ch.metadata["chunk_index"] = idx
            ch.metadata["total_chunks"] = len(chunks)
            all_chunks.append(ch)

    logger.info("Total multimodal chunks ready for ChromaDB: %d", len(all_chunks))

    # 4. Ingest into ChromaDB
    vector_store = get_chroma_vector_store(reset=reset)

    total_chunks = len(all_chunks)
    total_batches = (total_chunks + batch_size - 1) // batch_size

    for i in range(0, total_chunks, batch_size):
        batch = all_chunks[i : i + batch_size]
        curr_batch = (i // batch_size) + 1
        logger.info("Ingesting batch %d/%d (%d chunks)...", curr_batch, total_batches, len(batch))
        vector_store.add_documents(documents=batch)

    logger.info(
        "Phase 3 Multimodal Ingestion successfully completed! All text, OCR scans, and image descriptions are indexed."
    )
    return total_chunks


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Phase 3 Multimodal Ingestion Pipeline")
    parser.add_argument("--reset", action="store_true", help="Reset ChromaDB collection before ingestion")
    parser.add_argument("--skip-images", action="store_true", help="Skip vision summarization of image directory")
    parser.add_argument("--batch-size", type=int, default=100, help="Batch size for vector ingestion")

    args = parser.parse_args()
    try:
        count = ingest_v3(reset=args.reset, skip_images=args.skip_images, batch_size=args.batch_size)
        print(f"\n[DONE] Ingestion V3 completed successfully. Total indexed chunks: {count}")
    except Exception as err:
        print(f"\n[ERROR] Ingestion V3 failed: {err}", file=sys.stderr)
        sys.exit(1)
