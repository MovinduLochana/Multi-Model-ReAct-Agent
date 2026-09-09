# Configuration Guide: Ashen Era Lore Master

This directory contains configuration templates and profiles for deploying and evaluating the **Ashen Era Lore Master (Chief Archivist)** system for the **SLIIT Codefest 2026 AI Competition**.

---

## 📁 Available Configuration Files

| File | Intended Deployment Mode | Key Characteristics |
|---|---|---|
| [`.env.example`](.env.example) | Canonical Template | Complete list of all supported variables and inline documentation |
| [`cloud.env.example`](cloud.env.example) | **Full Cloud Mode** | Neo4j Aura Cloud, ChromaDB Cloud (2,325 chunks), Voyage AI (`voyage-4-large`, 1024d) |
| [`local_offline.env.example`](local_offline.env.example) | **Local Storage Mode** | Local NetworkX JSON graph, Local ChromaDB (2,311 chunks), Local ONNX MiniLM (384d) |

---

## 🚀 Quick Setup

To configure the system:

1. Copy the desired profile to `src/code/.env`:
   ```powershell
   # For full cloud deployment:
   Copy-Item configuration-example/cloud.env.example src/code/.env

   # Or for local storage deployment:
   Copy-Item configuration-example/local_offline.env.example src/code/.env
   ```

2. Open `src/code/.env` and insert your API keys:
   - `OPENAI_API_KEY`: Your OpenRouter API key (`sk-or-v1-...`).
   - If using Neo4j Cloud: `NEO4J_URI`, `NEO4J_PASSWORD`.
   - If using Chroma Cloud: `CHROMA_API_KEY`, `CHROMA_TENANT`.

3. Launch the application:
   ```powershell
   .\run_prod.ps1
   # Or in development mode:
   .\run_dev.ps1
   ```

---

## 🔄 Dynamic Runtime Switching (No Restart Required)

The backend (`src/code/service_state.py`) and Next.js frontend support **live runtime switching**. You can toggle between Cloud and Local services in real-time via:
- The **Service Mode Switcher** dropdown in the top navigation bar of the web application (`http://localhost:3000`).
- The REST API endpoint: `POST http://127.0.0.1:8000/api/services` with `{ "master_mode": "cloud" | "local" }`.

When switched, the agent automatically aligns embedding dimensions:
- **Cloud Vector Store**: Paired with Voyage AI (1024-dimensional embeddings).
- **Local Vector Store**: Paired with Local ONNX MiniLM (384-dimensional embeddings).
- **Cloud Knowledge Graph**: Traverses Neo4j Aura via Cypher query depth expansion.
- **Local Knowledge Graph**: Traverses `ashen_knowledge_graph.json` via NetworkX BFS.

---

## 🔐 Security & Hygiene
- **Never commit `.env` files** containing live API keys.
- The `.gitignore` files at the root and in `src/code/` explicitly ignore `.env` files.
- Upstream rate limits (HTTP 429) are mitigated automatically by the built-in **Tenacity exponential backoff** subsystem (`src/code/api_utils.py`).
