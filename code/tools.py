"""
Tool Definition Module (Phase 2) for Ashen Era Lore Master.

Equips the ReAct agent with:
1. search_ashen_archives: Filterable similarity search by category (chronicles, codex, wiki, ephemera).
2. read_full_document: Retrieval of complete, unchunked document text with fuzzy fallback matching.
"""

import os
import difflib
import logging
from pathlib import Path
from typing import Dict, List, Optional

from langchain_core.tools import tool
from langchain_chroma import Chroma
import pymupdf
import docx

import config
from vector_client import get_chroma_vector_store
from vision_utils import call_vision_api, encode_image_to_base64

logger = logging.getLogger("Tools")

# Cached vector store instance across tool calls
_VECTOR_STORE: Optional[Chroma] = None

# Cached registry of all available document files in the archive: {filename_lower: Path}
_DOCUMENT_REGISTRY: Optional[Dict[str, Path]] = None


def get_vector_store() -> Chroma:
    """Returns singleton Chroma vector store client with error handling."""
    global _VECTOR_STORE
    if _VECTOR_STORE is None:
        _VECTOR_STORE = get_chroma_vector_store()
    return _VECTOR_STORE


def get_document_registry() -> Dict[str, Path]:
    """Builds and caches a lookup map of all available document files."""
    global _DOCUMENT_REGISTRY
    if _DOCUMENT_REGISTRY is not None:
        return _DOCUMENT_REGISTRY

    registry: Dict[str, Path] = {}
    for d in config.DEFAULT_DATA_DIRS:
        target_dir = Path(d).resolve()
        if target_dir.exists() and target_dir.is_dir():
            for p in target_dir.rglob("*"):
                if p.is_file() and p.suffix.lower() in (".pdf", ".docx", ".md", ".txt"):
                    registry[p.name.lower()] = p

    _DOCUMENT_REGISTRY = registry
    return _DOCUMENT_REGISTRY


@tool
def search_ashen_archives(query: str, category: Optional[str] = None) -> str:
    """
    Search the Ashen Era lore archives for historical records, factions, relics,
    characters, battles, accords, and world ephemera.

    Use this tool whenever you need to verify facts, find specific entity names,
    discover relationships between historical figures, or locate source documents.

    Args:
        query (str): Highly specific search query string. For best retrieval quality,
                     include specific proper nouns (e.g., 'House Morvain banner',
                     'Ederon Fellgard faction', 'Gauntlet of Sorrowfell year forged',
                     'War of Drowned Light victor', 'Ignatz Ashgrove portrait').
        category (str, optional): Optional category filter to narrow the search.
                     Allowed values: 'chronicles', 'codex', 'wiki', 'ephemera'.
                     Use 'ephemera' when searching for letters, decrees, ledgers, or trial transcripts.
                     Use 'codex' when searching for official bestiary plates, weapon bindings, or garrison stats.
                     Use 'chronicles' when searching for narrative novel accounts.
                     Use 'wiki' when searching for encyclopedic overview articles.
                     Defaults to None (searches across the entire archive).

    Returns:
        str: Formatted text chunks from the top 5 most relevant documents with source filenames.
    """
    try:
        vs = get_vector_store()
        search_kwargs: Dict[str, Any] = {"k": 5}

        # Apply category metadata filter if provided
        if category and category.strip():
            cat_clean = category.strip().lower()
            # Acceptable standard categories
            if cat_clean in ("chronicles", "codex", "wiki", "ephemera"):
                search_kwargs["filter"] = {"category": cat_clean}

        results = vs.similarity_search(query, **search_kwargs)

        # Resilient fallback: If category filter yielded 0 results, retry broadly across the entire archive
        if not results and "filter" in search_kwargs:
            logger.info("Filtered search for '%s' (category=%s) yielded 0 results. Retrying without filter...", query, category)
            results = vs.similarity_search(query, k=search_kwargs.get("k", 5))

        if not results:
            filter_msg = f" (filtered by category='{category}')" if category else ""
            return (
                f"No archive records found matching query: '{query}'{filter_msg}. "
                "Try searching with different keywords, omitting the category filter, or using entity aliases."
            )

        cat_header = f" [Category Filter: {category.lower()}]" if category else ""
        formatted_outputs = [f"=== Search Results for: '{query}'{cat_header} (Found {len(results)} sources) ===\n"]

        for idx, doc in enumerate(results, start=1):
            source_file = doc.metadata.get("source_file") or doc.metadata.get("filename", "unknown_file")
            doc_category = doc.metadata.get("category", "general")
            chunk_idx = doc.metadata.get("chunk_index", 0)

            chunk_text = (
                f"--- [Source {idx}]: {source_file} (Category: {doc_category}, Chunk: {chunk_idx}) ---\n"
                f"{doc.page_content.strip()}\n"
            )
            formatted_outputs.append(chunk_text)

        formatted_outputs.append("=== End of Search Results ===")
        return "\n".join(formatted_outputs)

    except Exception as e:
        error_msg = f"Archive search encountered an error: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return f"[SEARCH ERROR]: Unable to complete query '{query}'. Details: {str(e)}"


@tool
def read_full_document(filename: str) -> str:
    """
    Retrieve the complete, unchunked text of a specific historical document from the archive.

    Use this tool when vector search snippets cut off mid-sentence, when you need the complete
    context of a decree, contract, letter, trial transcript, or when you need to inspect full
    tables or figure descriptions in a codex or wiki article.

    Args:
        filename (str): The exact filename of the document as discovered from the metadata
                        of a previous search_ashen_archives result
                        (e.g., 'house_morvain.md', 'the_accord_of_mournthrone.md',
                               'contract_concerning_halvard_cindervale.pdf',
                               'the_annals_of_the_ashen_era.pdf').

    Returns:
        str: The full unchunked text content of the document, or a helpful diagnostic error
             with suggestions if the filename does not exist.
    """
    clean_name = filename.strip().strip("'\"").lower()
    registry = get_document_registry()

    target_path = registry.get(clean_name)

    # If exact name match failed, attempt fuzzy matching against known archive files
    if not target_path or not target_path.exists():
        available_names = list(registry.keys())
        close_matches = difflib.get_close_matches(clean_name, available_names, n=3, cutoff=0.5)

        suggestions_str = ""
        if close_matches:
            suggestions_str = f" Did you mean one of these? {close_matches}."

        return (
            f"[DOCUMENT NOT FOUND]: The document '{filename}' does not exist in the Ashen Era archives.{suggestions_str} "
            "Please check the spelling or run search_ashen_archives first to discover the exact source filename."
        )

    try:
        ext = target_path.suffix.lower()
        full_text = ""

        if ext == ".pdf":
            doc = pymupdf.open(str(target_path))
            pages = [doc[i].get_text("text").strip() for i in range(len(doc))]
            full_text = "\n\n".join([p for p in pages if p])
            doc.close()

        elif ext == ".docx":
            doc = docx.Document(str(target_path))
            lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        lines.append(" | ".join(cells))
            full_text = "\n\n".join(lines)

        elif ext in (".md", ".txt"):
            for enc in ("utf-8", "utf-8-sig", "latin-1"):
                try:
                    with open(target_path, "r", encoding=enc) as fp:
                        full_text = fp.read()
                    break
                except UnicodeDecodeError:
                    continue

        if not full_text.strip():
            return f"[EMPTY DOCUMENT]: Document '{target_path.name}' contains no readable text (it may be a scanned figure plate)."

        # Safeguard for extremely long volumes (e.g., 250-page novel chronicles) to protect LLM context windows
        MAX_SAFE_CHARS = 20000
        if len(full_text) > MAX_SAFE_CHARS:
            truncated = full_text[:MAX_SAFE_CHARS]
            return (
                f"=== Full Document: {target_path.name} (Total length: {len(full_text)} chars - showing first {MAX_SAFE_CHARS} chars) ===\n\n"
                f"{truncated}\n\n"
                f"=== [Truncated due to document length: Please use search_ashen_archives for specific chapters or sections] ==="
            )

        return f"=== Full Document: {target_path.name} ===\n\n{full_text}"

    except Exception as e:
        logger.error("Error reading full document %s: %s", target_path.name, str(e), exc_info=True)
        return f"[READ ERROR]: Failed to read '{target_path.name}'. Reason: {str(e)}"


# Cached lookup of all available image files in the archive: {filename_lower: Path}
_IMAGE_REGISTRY: Optional[Dict[str, Path]] = None


def get_image_registry() -> Dict[str, Path]:
    """Builds and caches a lookup map of all available lore image files."""
    global _IMAGE_REGISTRY
    if _IMAGE_REGISTRY is not None:
        return _IMAGE_REGISTRY

    registry: Dict[str, Path] = {}
    for d in config.DEFAULT_IMAGE_DIRS:
        target_dir = Path(d).resolve()
        if target_dir.exists() and target_dir.is_dir():
            for p in target_dir.rglob("*"):
                if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg"):
                    registry[p.name.lower()] = p

    _IMAGE_REGISTRY = registry
    return _IMAGE_REGISTRY


@tool
def analyze_visual_evidence(image_filename: str, specific_question: str) -> str:
    """
    Inspect and analyze a specific lore image, portrait, heraldic banner, or artifact figure plate.

    Use this tool whenever you need to answer questions about the appearance, visual details,
    colors, symbols, heraldry, banners, portraits, or engraved motifs of any character,
    faction, creature, or relic.

    WORKFLOW:
    1. First use `search_ashen_archives` to discover the exact image filename associated with
       an entity (e.g., searching for 'House Morvain banner' or 'Gauntlet of Sorrowfell portrait'
       reveals 'atmo_heraldry_faction_house_morvain.png' or 'atmo_relic_artifact_gauntlet_of_sorrowfell.png').
    2. Then call this tool passing that exact image filename and your specific question
       (e.g., 'What is the central emblem on this banner?', 'What object is the character holding?').

    Args:
        image_filename (str): The filename of the image file (e.g.,
                              'atmo_heraldry_faction_house_morvain.png',
                              'atmo_portrait_character_ignatz_ashgrove_the_oathless.png',
                              'plate_04_artifact_the_thrice_bound_edge.png').
        specific_question (str): The focused visual question to inspect on the image.

    Returns:
        str: The detailed visual observation from the Vision-Language Model.
    """
    clean_name = image_filename.strip().strip("'\"").lower()
    registry = get_image_registry()

    target_path = registry.get(clean_name)

    # Fuzzy suggestion fallback if exact filename match fails
    if not target_path or not target_path.exists():
        available_names = list(registry.keys())
        close_matches = difflib.get_close_matches(clean_name, available_names, n=3, cutoff=0.4)
        suggestions_str = ""
        if close_matches:
            suggestions_str = f" Did you mean one of these? {close_matches}."

        return (
            f"[IMAGE NOT FOUND]: The image file '{image_filename}' was not found in the archive.{suggestions_str} "
            "Please use search_ashen_archives first to locate the exact image filename referenced in the wiki or codex."
        )

    try:
        logger.info("Analyzing image %s for question: %s", target_path.name, specific_question)
        b64 = encode_image_to_base64(target_path)
        vlm_observation = call_vision_api(b64, prompt=specific_question)

        return (
            f"=== Visual Analysis of {target_path.name} ===\n"
            f"Question: {specific_question}\n"
            f"Observation:\n{vlm_observation}"
        )
    except Exception as e:
        logger.error("Failed visual analysis on %s: %s", target_path.name, str(e), exc_info=True)
        return f"[VISION ERROR]: Unable to analyze image '{target_path.name}'. Reason: {str(e)}"


@tool
def traverse_knowledge_graph(entity_name: str, relationship_depth: int = 2) -> str:
    """
    Traverse the Ashen Era multi-hop Knowledge Graph to explore connections between
    characters, factions, locations, relics, accords, and conflicts up to a given depth.

    CRITICAL USAGE RULE:
    When asked a question requiring connections between multiple characters, locations,
    or items (multi-hop reasoning), you MUST first use this tool to map the relationships
    before searching the vector database.

    Args:
        entity_name (str): The name of the character, faction, location, artifact, or event
                           (e.g., 'Ignatz Cindervale', 'House Morvain', 'Ironfell Citadel',
                            'Ederon Fellgard', 'The Ashen Vanguard', 'Marrowwatch').
        relationship_depth (int, optional): Number of relationship hops to traverse (default 2, max 3).

    Returns:
        str: Structured markdown listing 1-hop and 2-hop connected entities, edge relations
             (MEMBER_OF, SEATED_AT, RULED_BY, BELLIGERENT_IN, HELD_BY, etc.), and entity properties.
    """
    try:
        import service_state
        from graph_builder import get_knowledge_graph
        kg = get_knowledge_graph()
        depth = max(1, min(int(relationship_depth), 3))
        kg_mode = service_state.get_service_mode("knowledge_graph")

        if kg_mode == "cloud" and config.NEO4J_URI and config.NEO4J_PASSWORD:
            logger.info("Traversing Knowledge Graph via Neo4j Aura for '%s'...", entity_name)
            res = kg.traverse_neo4j(entity_name, relationship_depth=depth)
        else:
            logger.info("Traversing Knowledge Graph via Local NetworkX for '%s'...", entity_name)
            res = kg.traverse(entity_name, relationship_depth=depth)

        return kg.format_traversal_as_markdown(res)
    except Exception as err:
        logger.error("Knowledge Graph traversal error for '%s': %s", entity_name, str(err), exc_info=True)
        return f"[KNOWLEDGE GRAPH ERROR]: Unable to traverse entity '{entity_name}'. Reason: {str(err)}"

