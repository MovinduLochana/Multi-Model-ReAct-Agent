# 🏛️ Ashen Era Lore Master — Chief Archivist

[![SLIIT Codefest 2026](https://img.shields.io/badge/SLIIT_Codefest-2026_AI_Challenge-blue.svg)](https://codefest.sliit.lk/)
[![Next.js](https://img.shields.io/badge/Next.js-16.3.4_Turbopack-black.svg)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg)](https://fastapi.tiangolo.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Cloud_%26_Local-orange.svg)](https://trychroma.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-Aura_Cloud_%26_NetworkX-008CC1.svg)](https://neo4j.com/)
[![Voyage AI](https://img.shields.io/badge/Embeddings-Voyage_4_Large-purple.svg)](https://voyageai.com/)
[![OpenRouter](https://img.shields.io/badge/LLM-OpenRouter_Unified-6366f1.svg)](https://openrouter.ai/)

> **An Autonomous Multimodal ReAct AI Agent and Knowledge Graph System** engineered for the **SLIIT Codefest 2026 AI Challenge**. Equipped with multi-hop graph reasoning, dense vector archive search, degraded historical scan OCR recovery, multimodal visual evidence inspection, dynamic Cloud ↔ Local runtime switching, and a Next.js 16 dark-mode interface.

---

## 📐 System Architecture

The **Chief Archivist** operates as a LangGraph ReAct decision cycle that connects a Next.js 16 client, a high-throughput FastAPI streaming backend, a dual-layer Knowledge Graph (Neo4j Aura + NetworkX), a hybrid vector store (Chroma Cloud + Local ChromaDB), and multimodal Vision-Language Models.

![Ashen Era Lore Master System Architecture](docs/imgs/diagram1.png)

### End-to-End Information Flow

```mermaid
graph TD
    User([Chronicler / User]) -->|Natural Language Query| WebUI[Next.js 16 Dark-Mode Web App]
    WebUI -->|SSE Stream POST /api/chat| FastAPIServer[FastAPI Streaming Backend]
    
    subgraph AgentLoop["Chief Archivist (LangGraph ReAct Loop)"]
        ReActOrchestrator[Thought & Planning Engine]
        
        ToolKG[traverse_knowledge_graph]
        ToolVector[search_ashen_archives]
        ToolDoc[read_full_document]
        ToolVision[analyze_visual_evidence]
        
        ReActOrchestrator --> ToolKG
        ReActOrchestrator --> ToolVector
        ReActOrchestrator --> ToolDoc
        ReActOrchestrator --> ToolVision
    end
    
    FastAPIServer --> AgentLoop
    
    subgraph StorageLayer["Hybrid Cloud / Local Knowledge Fabric"]
        Neo4j[(Neo4j Aura Cloud)] <-->|Runtime Switch| LocalKG[(Local NetworkX Graph)]
        ChromaCloud[(ChromaDB Cloud - 2,325 Chunks)] <-->|Runtime Switch| ChromaLocal[(Local ChromaDB - 2,311 Chunks)]
        VoyageAPI[Voyage AI 1024d via OpenRouter] <-->|Runtime Switch| LocalONNX[Local ONNX MiniLM 384d]
        DocStore[Primary Markdown & Degraded Scans]
        PlateStore[High-Res PNG Plates & Codex]
    end
    
    ToolKG --> Neo4j
    ToolKG --> LocalKG
    ToolVector --> ChromaCloud
    ToolVector --> ChromaLocal
    ToolVector -.-> VoyageAPI
    ToolVector -.-> LocalONNX
    ToolDoc --> DocStore
    ToolVision --> PlateStore
    
    AgentLoop -->|SSE Chunks: ACTION, OBSERVATION, FINAL_ANSWER| WebUI
    WebUI -->|Interactive Plate / Doc Modals| User
```

---

## 🛠️ Technology Stack

| Layer | Technologies | Purpose |
|---|---|---|
| **Frontend UI** | **Next.js 16.3.4 (App Router)**, **React 19**, **Turbopack**, **Tailwind CSS v4** | Ultra-responsive, streaming user interface with dark-mode palette |
| **Component System** | **shadcn**, **@base-ui/react**, **lucide-react**, **tw-animate-css** | Accessible, headless UI components, glowing border shine animations, and tooltips |
| **Markdown Engine** | **react-markdown**, **remark-gfm** | Live markdown rendering with regex citation preprocessing for 1-click plate/doc inspection |
| **Backend API** | **FastAPI**, **Uvicorn**, **SSE-Starlette**, **Pydantic v2** | Non-blocking Server-Sent Events, REST graph APIs, plate streaming, and service state management |
| **Agent Orchestration** | **LangChain**, **LangGraph ReAct Loop**, **Tenacity** | Multi-hop autonomous inquiry, exponential backoff rate-limit recovery, and recursion controls |
| **Knowledge Graph** | **Neo4j Aura Cloud** (`neo4j+s://`), **NetworkX** (Local) | Graph traversal across 164 entities and 360 multi-hop relationships |
| **Vector Database** | **ChromaDB Cloud** (`api.trychroma.com`), **Local ChromaDB** | 2,325 indexed dossier chunks with automatic category fallback |
| **Embeddings** | **Voyage AI (`voyage-4-large`, 1024d)** via OpenRouter, **ONNX MiniLM (384d)** | High-precision domain embeddings with auto-dimension alignment |
| **LLM & Vision (VLM)** | **OpenRouter API** (`gpt-4o-mini`, `nemotron-3.5`, etc.) | Always-online synthesis, reasoning, and visual heraldry plate analysis |
| **OCR Recovery** | **PyTesseract**, **PyMuPDF (fitz)**, **pdf2image** | Multi-pass OCR and rasterization for degraded `.scan.pdf` contracts |

---

## ✨ Key Features & Capabilities

### 1. 🔍 Anti-Truncation & Zero-Hallucination Protocol
- Every assertion synthesized by the Chief Archivist is grounded in primary archival documents, graph nodes, or pictorial plates.
- **Resilient Regex Citation Preprocessing**: Citations in any format (`[Visual Plate: atmo_*.png]`, `**Visual Plate:** atmo_*.png`, or `[Source: house_morvain.md]`) are parsed and rendered as clickable interactive badges.
- **Referenced Visual Evidence Gallery**: Referenced visual plates are automatically extracted from the final answer and previewed as thumbnails beneath the synthesis card.

### 2. 🌐 Dynamic Service Mode Switcher (Cloud ↔ Local)
- **One-Click Master Toggle**: Switch all dependencies (Vector DB, Embeddings, Knowledge Graph) between **Cloud** and **Local Offline Mode** on the fly without rebooting the server.
- **Granular Settings Dialog**: Independently configure individual services:
  - **Vector DB**: Chroma Cloud (2,325 records) $\leftrightarrow$ Local ChromaDB (2,311 records).
  - **Embeddings**: Voyage AI (1024d) $\leftrightarrow$ Local ONNX MiniLM (384d).
  - **Knowledge Graph**: Neo4j Aura $\leftrightarrow$ Local NetworkX JSON.
  - **LLM Orchestrator**: Locked to OpenRouter (*Always Online*).
  - **Max Reasoning Steps**: Dynamically tune the agent budget (10, 15, 20, or 25 iterations) for complex multi-hop chains.

### 3. 🕸️ Interactive Knowledge Graph Explorer
- Dedicated right-side split drawer with full-width expansion (up to 1,150px / `85vw`).
- **Hop Depth Filtering**: Select 1-Hop (direct connections) or 2-Hops (multi-step relational paths across factions, locations, and relics).
- **Node Jumping**: Click any connected entity in the relationship inspector to focus and traverse to that node.
- **Ask Agent Button**: Directly dispatch the inspected entity into the live inquiry stream.

### 4. ⚡ Real-Time Live Telemetry Feed
- Replaces static documentation with an active stream of tool actions, inputs, agent thoughts, observation excerpts, and discovered evidence badges.
- Visual step cards with color-coded badges for graph traversals (purple), vector searches (sky), document reads (amber), and vision inspections (emerald).

### 5. 💡 Universal Contextual Tooltips
- Integrated tooltips powered by Base UI / shadcn across every control:
  - Header status badges (API endpoint, LLM model, indexed plate count).
  - Cloud / Local master toggles and configuration sliders.
  - Knowledge Graph hop depth buttons and expand/collapse actions.
  - Agent step badges and thought bubbles.
  - Query submit button, starter example prompt cards, and modal actions.

---

## 📁 Repository Directory Structure

```text
d:\Hackthon\codefest\AI/
├── code/                             # Backend Python codebase & agent logic
│   ├── .venv/                        # Python virtual environment (CPython 3.14)
│   ├── .env                          # Backend environment variables (API keys)
│   ├── api.py                        # FastAPI server (SSE chat, graph, plates, services)
│   ├── service_state.py              # Dynamic Cloud ↔ Local runtime switcher
│   ├── agent.py                      # LangGraph ReAct agent & system prompts
│   ├── tools.py                      # KG, vector search, document reader, VLM tools
│   ├── config.py                     # Path configuration & model constants
│   ├── api_utils.py                  # Resilient LLM wrapper with Tenacity retries
│   ├── vision_utils.py               # Multimodal VLM client & plate caching
│   ├── logger.py                     # Step interception & prompts_log.md auditor
│   ├── ingestion_v3.py               # Ingestion pipeline (OCR + Voyage + ChromaDB)
│   ├── sync_to_neo4j.py              # Neo4j Aura Cloud graph synchronizer
│   ├── sync_chroma_cloud.py          # Chroma Cloud collection synchronizer
│   └── requirements.txt              # Pinned Python dependencies
│
├── web/                              # Next.js 16 App Router Frontend
│   ├── app/
│   │   ├── globals.css               # OKLCH dark mode tokens & animated border shine
│   │   ├── layout.tsx                # Root HTML layout with forced dark theme
│   │   └── page.tsx                  # Primary workspace (Chat stream, live telemetry)
│   ├── components/
│   │   ├── AgentStepCard.tsx         # Collapsible ReAct reasoning visualizer
│   │   ├── GraphExplorer.tsx         # Interactive multi-hop entity & relation browser
│   │   ├── ServiceModeSwitcher.tsx   # Cloud ↔ Local mode toggle & settings dialog
│   │   ├── PlateModal.tsx            # High-resolution visual plate viewer
│   │   ├── DocumentModal.tsx         # Un-truncated archival document reader
│   │   └── ui/                       # shadcn components (button, dialog, tooltip, switch...)
│   └── package.json                  # Frontend dependencies (Next 16, React 19)
│
├── docs/                             # Documentation & visual assets
│   └── imgs/
│       └── diagram1.png              # System Architecture Diagram
│
├── run_prod.ps1                      # 1-Click Production Launcher script
├── run_dev.ps1                       # Development launcher (FastAPI + Next.js dev)
├── run_dev.bat                       # Windows batch double-click launcher
└── README.md                         # Project documentation
```

---

## ⚙️ Configuration & Environment Setup

Configure your API credentials in `code/.env`:

```ini
# =====================================================================
# 1. OpenRouter (Unified LLM, Vision, and Voyage Embeddings)
# =====================================================================
OPENAI_API_KEY=sk-or-v1-your-openrouter-key-here
OPENAI_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openai/gpt-4o-mini
VISION_MODEL=openai/gpt-4o-mini
EMBEDDING_PROVIDER=openrouter
EMBEDDING_MODEL=voyage-4-large

# =====================================================================
# 2. Neo4j Aura Cloud (Graph Database)
# =====================================================================
NEO4J_URI=neo4j+s://f3f4ab7c.databases.neo4j.io
NEO4J_USERNAME=f3f4ab7c
NEO4J_PASSWORD=your-neo4j-password-here
NEO4J_DATABASE=f3f4ab7c

# =====================================================================
# 3. ChromaDB Cloud (Vector Database)
# =====================================================================
CHROMA_HOST=api.trychroma.com
CHROMA_API_KEY=ck-your-chroma-cloud-api-key-here
CHROMA_TENANT=f1f958da-e3f7-4f86-8b79-3b9946d3caa3
CHROMA_DATABASE=AI_Hackathon
```

---

## 🚀 How to Run the Application

### Option 1: 1-Click Production Launcher (Recommended)

From the project root in PowerShell:

```powershell
.\run_prod.ps1
```

**What this script does:**
1. Automatically resolves the virtual environment (`code/.venv`).
2. Checks for the Next.js production build (`web/.next`) and compiles it if needed (`bun run build`).
3. Cleans up any zombie processes occupying ports `8000` or `3000`.
4. Starts the FastAPI backend daemon on `http://127.0.0.1:8000`.
5. Starts the Next.js production server on `http://localhost:3000`.
6. Polls health endpoints until both services report 200 OK.
7. Automatically launches your default browser at **`http://localhost:3000`**.
8. Gracefully shuts down both background processes when you press **`Ctrl+C`**.

---

### Option 2: Development Mode (Live Hot-Reloading)

```powershell
# From workspace root:
.\run_dev.ps1
```
*(Or double-click `run_dev.bat` in File Explorer).*

---

### Option 3: Terminal CLI Mode (`main.py`)

If you prefer testing directly in the terminal:

```powershell
cd d:\Hackthon\codefest\AI\code
.\.venv\Scripts\python.exe main.py
```

**Single-Query Benchmark Mode:**
```powershell
# Multi-hop inquiry test
.\.venv\Scripts\python.exe main.py --query "Start with the creator of the Cinder-Wrought Aegis. Find out what location they died at, and then show me the visual heraldry of the faction that currently controls that location"
```

---

## 🔌 API Reference

The FastAPI backend exposes the following endpoints at `http://127.0.0.1:8000`:

| Endpoint | Method | Description |
|---|---|---|
| `/api/chat` | `POST` | Streams ReAct execution steps (`ACTION`, `OBSERVATION`, `FINAL_ANSWER`, `done`) via SSE |
| `/api/graph` | `GET` | Returns nodes and edges filtered by entity name and hop depth (`?entity=Morvain&depth=2`) |
| `/api/plates/{filename}` | `GET` | Dynamically serves high-resolution PNG plates from archive directories |
| `/api/documents/{filename}` | `GET` | Returns full un-truncated markdown dossier content for citation viewing |
| `/api/health` | `GET` | Returns backend health status, active LLM, Vision model, and indexed plate count |
| `/api/services` | `GET` | Returns current Cloud vs Local status across all individual services |
| `/api/services` | `POST` | Dynamically updates service configuration (`master_mode` or individual service) |

---

## 🏆 Competition Track Coverage & Verification

| Challenge Track | Capability Implemented | Verification Example |
|---|---|---|
| **Sub-track 1A: Rich Answers, Not Just Text** | Multimodal Vision inspection & high-res plate viewer | Queries analyzing fortress architecture or faction heraldry (`atmo_heraldry_faction_the_ashen_vanguard.png`) |
| **Sub-track 1B: Connecting Facts Across Thousands of Pages** | Multi-hop Knowledge Graph traversals (up to 25 reasoning steps) | *"Start with the creator of the Cinder-Wrought Aegis $\rightarrow$ death location $\rightarrow$ controlling faction $\rightarrow$ visual heraldry"* |
| **Sub-track 1C: Searching the Way a Human Does** | Dense semantic vector search + PyTesseract OCR for degraded ephemera | Recovering details from water-damaged contracts (`.scan.pdf`) concerning marsh revenants |

---

## 📜 Compliance & Transparency
All prompt templates, execution traces, and agent tool calls are automatically audited and recorded in [`code/prompts_log.md`](code/prompts_log.md) in full accordance with the competition's zero-hallucination and AI transparency guidelines.
