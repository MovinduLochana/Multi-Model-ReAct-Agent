# 🏛️ System Architecture: Ashen Era Lore Master (Chief Archivist)

**SLIIT Codefest 2026 AI Competition — Powered by IFS**  
**Challenge**: Intelligent Document Assistant  
**Primary Track**: **Sub-track 1B — Connecting Facts Across Thousands of Pages**  
*(With Full Synergistic Integration of Sub-track 1A: Rich Answers & Sub-track 1C: Searching the Way a Human Does)*

---

## 1. High-Level Architecture Overview

The **Chief Archivist** is an autonomous, multimodal ReAct (Reason + Act) agent and knowledge fabric built to comprehend, navigate, and synthesize the 415-document **Ashen Era Archive** (spanning novels, codices, wikis, letters, contracts, and pictorial plates).

Unlike conventional static Retrieval-Augmented Generation (RAG) systems that execute a single similarity lookup and succumb to fragmentation, the Chief Archivist operates an active **LangGraph cognitive loop**. It dynamically consults a **Dual-Layer Knowledge Graph (Neo4j Aura Cloud + NetworkX)** to trace relational lineages, performs **targeted dense vector retrieval (Chroma Cloud / Local ChromaDB via Voyage-4-Large / ONNX)**, inspects **un-truncated source documents**, and performs **multimodal visual heraldry inspection** via Vision-Language Models (VLMs).

![Ashen Era Lore Master Architecture Diagram](diagrams/diagram1.png)

---

## 2. End-to-End System Topology

The system is structured into four decoupled, highly resilient architectural tiers:

```mermaid
graph TD
    subgraph ClientTier["1. Presentation Tier (Next.js 16 App Router)"]
        User([Chronicler / User]) <-->|User Prompts & Telemetry| WebApp[Next.js 16 Dark-Mode Interface]
        WebApp --> ChatStream[SSE Chat Stream & Telemetry Feed]
        WebApp --> KGDrawer[Split-Drawer 2-Hop Graph Explorer]
        WebApp --> Modals[High-Res Plate & Document Modals]
    end

    subgraph APITier["2. API & Gateway Tier (FastAPI + SSE)"]
        FastAPIApp[FastAPI Async Server :8000]
        SSERoute[POST /api/chat - SSE Stream]
        GraphRoute[GET /api/graph - Entity Hop Filter]
        PlateRoute[GET /api/plates/:filename - Image Delivery]
        DocRoute[GET /api/documents/:filename - Full-Text Delivery]
        ServiceRoute[GET/POST /api/services - Runtime Switcher]
        
        ChatStream <--> SSERoute
        KGDrawer <--> GraphRoute
        Modals <--> PlateRoute
        Modals <--> DocRoute
        WebApp <--> ServiceRoute
    end

    subgraph AgentTier["3. Cognitive ReAct Engine (LangGraph + OpenRouter)"]
        Orchestrator[Chief Archivist ReAct Loop]
        PromptEngine[Zero-Hallucination Grounded Prompt]
        Resiliency[Tenacity Exponential Backoff Middleware]
        Auditor[prompts_log.md Audit Logger]
        
        FastAPIApp --> Orchestrator
        Orchestrator --> PromptEngine
        Orchestrator --> Resiliency
        Orchestrator --> Auditor
        
        subgraph Tools["Agent Tool Suite"]
            ToolKG[traverse_knowledge_graph]
            ToolVector[search_ashen_archives]
            ToolDoc[read_full_document]
            ToolVision[analyze_visual_evidence]
        end
        
        Orchestrator --> ToolKG
        Orchestrator --> ToolVector
        Orchestrator --> ToolDoc
        Orchestrator --> ToolVision
    end

    subgraph StorageTier["4. Knowledge & Storage Fabric (Cloud ↔ Local Dual-Mode)"]
        ServiceSwitcher{Service State Manager}
        
        subgraph GraphFabric["Knowledge Graph (164 Entities, 360 Edges)"]
            Neo4j[(Neo4j Aura Cloud - Cypher)]
            NetX[(Local NetworkX MultiDiGraph JSON)]
        end
        
        subgraph VectorFabric["Vector Database (2,325 Chunks)"]
            ChromaCloud[(ChromaDB Cloud Cluster)]
            ChromaLocal[(Local ChromaDB Persistent)]
        end
        
        subgraph EmbeddingFabric["Embeddings"]
            VoyageAPI[Voyage-4-Large 1024d via OpenRouter]
            ONNXMini[Local ONNX all-MiniLM-L6-v2 384d]
        end
        
        subgraph CorpusFabric["Primary Archive Files"]
            RawDocs[Novels, Wikis, Degraded Scans]
            Plates[Heraldic Banners, Portraits, Figures]
            OCRCache[(scanned_ocr_cache.json)]
        end
        
        ToolKG --> ServiceSwitcher
        ToolVector --> ServiceSwitcher
        ToolDoc --> RawDocs
        ToolVision --> Plates
        
        ServiceSwitcher -.-> Neo4j
        ServiceSwitcher -.-> NetX
        ServiceSwitcher -.-> ChromaCloud
        ServiceSwitcher -.-> ChromaLocal
        ServiceSwitcher -.-> VoyageAPI
        ServiceSwitcher -.-> ONNXMini
    end
```

---

## 3. Core Component Deep-Dive

### 3.1 Cognitive ReAct Engine (`src/code/agent.py`)

The agent is implemented using `langgraph.prebuilt.create_react_agent`, configured with a stateful system prompt instructing the agent to act as the **Chief Archivist of the Ashen Era**.

#### Cognitive Cycle:
1. **User Inquiry Ingestion**: Ingests user queries alongside multi-turn conversational history (`HumanMessage`, `AIMessage`).
2. **Thought Formulation**: Analyzes missing pieces of evidence, identifying whether entities, multi-hop links, or visual attributes are required.
3. **Action Dispatch**: Selects one of the 4 specialized tools:
   - `traverse_knowledge_graph(entity_name, relationship_depth=2)`: Enforces **Knowledge-Graph-First** traversal for questions mentioning characters, factions, or places.
   - `search_ashen_archives(query, category)`: Executes dense similarity search against chunked text, filtered by category (`chronicles`, `codex`, `wiki`, `ephemera`, `visuals`).
   - `read_full_document(filename)`: Retrieves the un-truncated, full text of referenced documents to prevent context cutoff.
   - `analyze_visual_evidence(image_filename, specific_question)`: Multimodal VLM inspection of heraldry, banner colors, weapon motifs, and portraits.
4. **Observation Processing**: Parses tool returns and re-enters the ReAct thought loop.
5. **Grounded Synthesis**: Once all facts are assembled, synthesizes an un-hallucinated response with mandatory inline bracket citations (`[Source: filename.md]`, `[Visual Plate: atmo_*.png]`).

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Web UI
    participant API as FastAPI Server
    participant AG as ReAct Agent (LangGraph)
    participant KG as Knowledge Graph
    participant VEC as ChromaDB Vector Store
    participant VLM as Vision API (OpenRouter)
    participant AUD as prompts_log.md

    U->>API: POST /api/chat {query: "Creator of Cinder-Wrought Aegis death location & banner?"}
    API->>AG: Initialize ReAct Stream (recursion_limit=34)
    
    rect rgb(30, 41, 59)
        Note over AG: Step 1: Multi-Hop Graph Traversal
        AG->>API: SSE Event: ACTION traverse_knowledge_graph("Cinder-Wrought Aegis")
        AG->>KG: Query 2-hop edges for Aegis
        KG-->>AG: Returns: Aegis FORGED_BY Halvard Cindervale, DIED_AT Ironfell Citadel
        AG->>API: SSE Event: OBSERVATION (Entity connections)
    end

    rect rgb(30, 41, 59)
        Note over AG: Step 2: Relational Search for Controlling Faction
        AG->>API: SSE Event: ACTION search_ashen_archives("Ironfell Citadel controlling faction")
        AG->>VEC: Similarity search query
        VEC-->>AG: Source: house_morvain.md (Ruled by House Morvain, Seat: Ironfell)
        AG->>API: SSE Event: OBSERVATION (house_morvain.md snippets)
    end

    rect rgb(30, 41, 59)
        Note over AG: Step 3: Multimodal Vision Heraldry Inspection
        AG->>API: SSE Event: ACTION analyze_visual_evidence("atmo_heraldry_faction_house_morvain.png", "What are the colors and symbols?")
        AG->>VLM: Transmit Base64 image payload + focused question
        VLM-->>AG: Two crossed keys, ivory and sable field, gold skull crest
        AG->>API: SSE Event: OBSERVATION (Visual features verified)
    end

    Note over AG: Step 4: Final Synthesis & Grounding
    AG->>API: SSE Event: FINAL_ANSWER (Markdown with inline citations & plate badges)
    AG->>AUD: Append complete trace to prompts_log.md
    API-->>U: Render formatted response, live telemetry, and visual evidence cards
```

---

### 3.2 Knowledge Graph Engine (`src/code/graph_builder.py` & `sync_to_neo4j.py`)

To solve the central challenge of **Sub-track 1B (Connecting Facts Across Thousands of Pages)**, the system constructs a canonical knowledge graph extracting 164 entities and 360 multi-hop relationships.

- **Entity Types**: `Character`, `Faction`, `Location`, `Artifact`, `Accord`, `Conflict`, `Creature`.
- **Relational Edges**: `FORGED_BY`, `HELD_BY`, `SEATED_AT`, `RULED_BY`, `MEMBER_OF`, `BELLIGERENT_IN`, `RATIFIED_BY`, `ALLIED_WITH`, `SLIGHTED_BY`, `LOCATED_IN`.
- **Dual-Engine Implementation**:
  1. **Cloud Mode**: Neo4j Aura Graph Database (`neo4j+s://`) queried with Cypher graph pattern expansions:
     ```cypher
     MATCH (e:Entity {name: $entity})-[r*1..2]-(connected)
     RETURN e, r, connected LIMIT 50
     ```
  2. **Local Mode**: NetworkX `MultiDiGraph` serialized to `ashen_knowledge_graph.json` with breadth-first search (BFS) traversal, substring/fuzzy entity matching (`difflib`), and bidirectional edge discovery.

---

### 3.3 Hybrid Vector Store & Ingestion Pipeline (`src/code/ingestion_v3.py`)

The ingestion pipeline processes the heterogeneous 415-document archive with specialized parsing paths:

| File Format | Ingestion Technique | Metadata Tagging |
|---|---|---|
| **Markdown Wiki (`.md`)** | Markdown structure preservation, infobox extraction, wikilink parsing | `category: wiki`, `source_file`, `chunk_index` |
| **Narrative Chronicles (`.pdf`, `.docx`)** | Recursive token splitting (500 token chunks, 50 token overlap) | `category: chronicles`, `file_type: pdf/docx` |
| **Official Codices (`.pdf`)** | Table extraction, figure cross-references, stat block preservation | `category: codex`, `file_type: pdf` |
| **Degraded Ephemera (`.scan.pdf`)** | **Multi-Pass OCR**: High-res PyMuPDF pixmap rasterizer $\rightarrow$ PyTesseract $\rightarrow$ VLM OCR fallback $\rightarrow$ local cache | `category: ephemera`, `file_type: scan` |
| **Pictorial Plates (`.png`, `.jpg`)** | VLM pre-summarization: visual descriptions computed and indexed into vector space | `category: visuals`, `type: visual_description` |

#### Dimension-Aligned Dual Vector Storage:
- **Cloud Target**: ChromaDB Cloud hosted cluster (`api.trychroma.com`, collection: `ashen_lore`, 2,325 chunks), indexed with Voyage AI's **`voyage-4-large`** (1024-dimensional dense vectors).
- **Local Target**: Local ChromaDB persistent SQLite/HNSW store (`./chroma_db`, 2,311 chunks), indexed with **ONNX `all-MiniLM-L6-v2`** (384-dimensional dense vectors).

---

### 3.4 Dynamic Service Runtime Switcher (`src/code/service_state.py`)

A distinctive engineering achievement is the **dynamic runtime switcher**. Without restarting either the Python backend or the Next.js frontend, judges or users can toggle services across cloud and local modes:

```python
# Automatic embedding dimension alignment on toggle
if service == "vector_db" and auto_sync_embeddings:
    _STATE["embeddings"] = mode  # Switches 1024d Voyage <--> 384d MiniLM
```

The system continuously exposes its status via `GET /api/services` and `GET /api/health`.

---

### 3.5 Next.js 16 Web Application (`src/web/`)

The presentation layer is built on the modern **Next.js 16 App Router** powered by **Turbopack**, **React 19**, and **Tailwind CSS v4**.

- **Server-Sent Events (SSE) Stream Listener**: Consumes real-time reasoning events (`ACTION`, `OBSERVATION`, `FINAL_ANSWER`, `ERROR`) without polling.
- **Collapsible Reasoning Feed (`AgentStepCard.tsx`)**: Displays thoughts, actions, and observations in color-coded badges (purple for KG, sky for vector search, amber for document reads, emerald for vision).
- **Interactive Knowledge Graph Explorer (`GraphExplorer.tsx`)**: Slide-out drawer supporting 1-hop and 2-hop entity filtering, interactive node focus jumping, and one-click "Ask Agent" entity dispatch.
- **High-Resolution Visual Plate Modal (`PlateModal.tsx`)**: Dynamically previews referenced PNG heraldic plates, weapons, and maps directly alongside answers.
- **Full Archival Document Reader (`DocumentModal.tsx`)**: Inspects un-truncated source files referenced in citations.
- **Contextual Tooltip Subsystem**: Headless tooltips on all controls powered by `@base-ui/react` and `shadcn`.

---

## 4. API Specification

The FastAPI backend exposes the following REST and streaming endpoints:

| Endpoint | Method | Request Payload | Response / Event Type |
|---|---|---|---|
| `/api/chat` | `POST` | `ChatRequest(query, conversation_history, max_iterations)` | `text/event-stream` (SSE tokens: `ACTION`, `OBSERVATION`, `FINAL_ANSWER`, `done`) |
| `/api/graph` | `GET` | Query params: `entity` (str), `depth` (int 1-3) | `JSON`: `{ found, entity, type, attributes, connections_by_depth }` |
| `/api/plates/{filename}` | `GET` | Path param: `filename` (str) | `image/png` (binary stream from archive cache) |
| `/api/documents/{filename}`| `GET` | Path param: `filename` (str) | `JSON`: `{ filename, content, length, truncated }` |
| `/api/services` | `GET` | None | `JSON`: Current cloud/local state across all services |
| `/api/services` | `POST` | `ServiceUpdateRequest(master_mode, service, mode, auto_sync)` | `JSON`: Updated service state dictionary |
| `/api/health` | `GET` | None | `JSON`: Health status, active models, indexed plate count |

---

## 5. Resiliency & Enterprise Hardening

1. **Tenacity Exponential Backoff (`src/code/api_utils.py`)**:
   - Catches HTTP 429 (`ResourceExhausted`) and 5xx network interruptions.
   - Retries up to 5 times with backoff sequence: `2s ➔ 4s ➔ 8s ➔ 16s ➔ 32s`.
2. **Anti-Truncation Protection (`src/code/tools.py`)**:
   - The agent detects abrupt chunk boundaries and automatically invokes `read_full_document` up to a safe 20,000 character limit.
3. **Auditability & Zero-Hallucination Protocol (`src/code/logger.py`)**:
   - Every user prompt, complete system prompt, intermediate tool invocation, raw observation, and final output is permanently logged to `code/prompts_log.md`.
