# Ashen Era Lore Master — Chief Archivist Multimodal ReAct Agent (Phase 3)
**SLIIT Codefest 2026 AI Competition**

---

## 🏛️ Project Overview
The **Chief Archivist** is a Multimodal ReAct (Reason + Act) agent designed for the **"Ashen Era"** fantasy universe. Built to tackle Sub-track 1A (*Rich Answers, Not Just Text*), 1B (*Connecting Facts Across Thousands of Pages*), and 1C (*Searching the Way a Human Does*), it combines:
- **Full-Text Retrieval**: Over clean PDFs, Word DOCX documents, Markdown wikis, and in-world ephemera.
- **Optical Character Recognition (OCR)**: Extracts text from heavily degraded `.scan.pdf` documents using PyTesseract with automatic VLM OCR fallback.
- **Multimodal Vision Analysis**: Directly inspects heraldic banners, character portraits, weapon figure plates, and creature illustrations via Vision-Language Models (VLM).
- **Enterprise Tenacity Resiliency**: Handles API rate-limiting (HTTP 429) with exponential backoff retries.
- **Conversational Memory & Auditability**: Maintains multi-turn context and logs all reasoning steps into `prompts_log.md` for AI disclosure compliance.

---

## 📁 Repository Structure
```text
code/
├── .venv/                         # Python virtual environment
├── .env                           # Environment configuration (git-ignored)
├── .env.example                   # Configuration template
├── requirements.txt               # Project dependencies (including OCR & parsing)
├── config.py                      # Centralized paths, model endpoints, and directories
├── api_utils.py                   # Tenacity exponential backoff & ResilientChatOpenAI
├── vision_utils.py                # Base64 image encoding, VLM client, and image description cache
├── logger.py                      # Intercepts reasoning steps, manages memory, writes prompts_log.md
├── tools.py                       # search_ashen_archives, read_full_document, analyze_visual_evidence
├── agent.py                       # ReAct agent orchestration with multimodal system prompt
├── ingestion_v3.py                # Multimodal ingestion: OCR (.scan.pdf) + image summarization + ChromaDB
├── main.py                        # Interactive CLI with conversational memory & streaming visualizer
├── image_descriptions_cache.json  # Cached VLM image descriptions (economical token usage)
└── prompts_log.md                 # Full competition audit trail of prompts and reasoning chains
```

---

## 📦 System Dependencies & Installation

### 1. Python Dependencies
All Python packages are pinned in `requirements.txt`:
```powershell
cd d:\Hackthon\codefest\AI\code
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. OCR System-Level Dependencies (Optional / Recommended)
The pipeline is designed with **zero-crash fallbacks**. If system binaries are missing, it automatically falls back to PyMuPDF page rendering and VLM OCR. For local offline OCR:
- **Tesseract OCR (Windows)**:
  Download the installer from [UB-Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) or install via chocolatey/winget:
  ```powershell
  winget install UB-Mannheim.TesseractOCR
  ```
  If installed in a non-standard path, add to `.env`:
  ```env
  TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
  ```
- **Poppler for pdf2image (Windows)**:
  Download Poppler for Windows and add the `bin/` folder to your system PATH. If absent, `ingestion_v3.py` automatically uses **PyMuPDF's built-in high-resolution rasterizer** without requiring Poppler.

---

## 🌐 Running the Production Chainlit GUI (`app.py`)

For the hackathon demonstration and visual evaluation, launch the **Chainlit Web GUI**:
```powershell
.\.venv\Scripts\chainlit.exe run app.py -w
```
Or with an active virtual environment:
```powershell
chainlit run app.py -w
```

### GUI Highlights:
- **Collapsible Reasoning Steps**: Watch the agent formulate its Thought, select an Action, and receive Observations in real-time.
- **Inline Multimodal Visuals**: When `analyze_visual_evidence` is invoked on heraldic banners or plates, the image is rendered directly in the chat interface next to the answer.
- **Multi-Hop Knowledge Graph**: View 1-hop and 2-hop entity relationships and properties before vector searching.
- **Fail-Safe Resiliency**: Catches API rate limits or network blips and displays helpful in-chat alerts without crashing.

---

## 🖥️ How to Use the CLI (`main.py`)

The terminal interface for interacting with the Chief Archivist is `main.py`. It supports two distinct operating modes:
1. **Interactive REPL Mode** (with conversational memory across turns).
2. **One-Shot Query Mode** (for automated testing, benchmarks, and single questions).


---

### Mode 1: Interactive REPL (Conversational Session)

Launch the interactive terminal session:
```powershell
.\.venv\Scripts\python.exe main.py
```

Upon launching, the CLI displays the system configuration banner:
```text
======================================================================
      ASHEN ERA LORE MASTER — CHIEF ARCHIVIST (PHASE 3: MULTIMODAL)
                SLIIT Codefest 2026 AI Challenge
======================================================================

 LLM Model:    nvidia/nemotron-3.5-lightning:free (https://openrouter.ai/api/v1)
 Vision Model: nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free
 Embeddings:   all-MiniLM-L6-v2 (Provider: local)
 Vector DB:    ChromaDB ('ashen_lore' | Cloud: False)
 Tools:        search_ashen_archives, read_full_document, analyze_visual_evidence
 Audit Log:    prompts_log.md
 Resiliency:   Tenacity exponential backoff (max 5 retries)
----------------------------------------------------------------------
Type your lore question below.
Commands: 'clear' to reset conversation memory | 'exit' or 'q' to quit.

Ashen Archivist [Turn 1] >
```

#### Conversational Memory & Pronoun Resolution:
You can ask follow-up questions naturally without re-stating entity names. The agent retains context for up to 5 conversation turns:

```text
Ashen Archivist [Turn 1] > Who is the master of Ironfell Citadel according to the archives?
... (Archivist searches wiki, discovers House Morvain and Lord Kenneth Morvain) ...

Ashen Archivist [Turn 2] > What heraldry symbols do they use on their banner?
... (Archivist recognizes "they" refers to House Morvain, inspects banner plate) ...
```

#### In-Session Commands:
- `clear` or `/clear`: Clears conversational memory and resets the turn counter back to Turn 1.
- `exit`, `quit`, or `q`: Exits the CLI session gracefully.

---

### Mode 2: One-Shot Query Mode (`--query`)

Run individual questions directly from PowerShell or bash without entering the interactive loop:
```powershell
.\.venv\Scripts\python.exe main.py --query "<YOUR_QUESTION>"
```

This mode is ideal for:
- Automated evaluations and grading scripts.
- Running targeted benchmark questions.
- Generating quick audit log entries.

---

## 🔍 Understanding the Real-Time Streaming Output

During execution, the CLI streams the agent's internal cognitive cycle in real-time:

```text
User Question
    │
    ▼
[Iteration 1 - THOUGHT]   --> Agent explains internal plan & missing facts
    │
    ▼
[ACTION] <tool_name>      --> Selected tool + target query / arguments
    │
    ▼
[OBSERVATION]             --> Archive text snippet, document extract, or VLM vision output
    │
    ▼
(Repeats if multi-hop reasoning is needed...)
    │
    ▼
[FINAL ARCHIVIST ANSWER]  --> Grounded synthesis with citations ([Source: ...], [Visual Plate: ...])
```

### Visual Log Indicators:
1. **`[Archivist Consulting Lore]...`**: Indicates the ReAct loop has initialized.
2. **`[Iteration N - THOUGHT]`**: The agent's internal rationale determining what information is missing.
3. **`[ACTION] <tool_name>`**:
   - `search_ashen_archives`: Vector database search with query and category filters (`chronicles`, `codex`, `wiki`, `ephemera`, `visuals`).
   - `read_full_document`: Direct full-text retrieval of an unchunked artifact, letter, contract, or ledger.
   - `analyze_visual_evidence`: Active VLM inspection of an image file with a specific targeted question.
4. **`[OBSERVATION]`**: The verbatim output returned by the tool (vector snippets, document text, or visual analysis).
5. **`==================== FINAL ARCHIVIST ANSWER ====================`**: The synthesized response containing strictly verified facts and explicit bracket citations (`[Source: ...]`, `[Visual Plate: ...]`).

---

## 💡 Example Queries by Competition Track

### 1. Degraded Scanned Documents & OCR (Ephemera)
Questions targeting text that only exists inside `.scan.pdf` files:
```powershell
.\.venv\Scripts\python.exe main.py --query "What are the details mentioned in the contract concerning the marsh revenant?"
```
*What happens:*
- The agent invokes `search_ashen_archives(query="marsh revenant contract")`.
- It retrieves `contract_concerning_marsh_revenant.scan.pdf` (Category: `ephemera`, `file_type: scan`).
- It extracts and synthesizes the articles of the *Breaker-Ward Contract of Fenspire*.

---

### 2. Visual Record Metadata & Codex Plates
Questions about official recorded figure plates or stat blocks:
```powershell
.\.venv\Scripts\python.exe main.py --query "Are there any visual records or plates showing Crookgate Keep? If so, what do they look like?"
```
*What happens:*
- The agent finds `plate_03_location_crookgate_keep.png` (`type: visual_description`).
- It reports the parchment double border, burgundy lettering, and the exact recorded garrison strength: **`6,970 souls under arms`**.

---

### 3. Active Multimodal Vision Inspection (Banners & Heraldry)
Questions requiring direct visual analysis of image colors and emblems:
```powershell
.\.venv\Scripts\python.exe main.py --query "I need to know the exact colors and heraldry symbols used by House Morvain and the Iron Ring Cartel based on their visual heraldry files."
```
*What happens:*
- Iteration 1: Searches archive, discovers `atmo_heraldry_faction_house_morvain.png` and `atmo_heraldry_faction_the_iron_ring_cartel.png`.
- Iteration 2: Calls `analyze_visual_evidence` on House Morvain (`two crossed keys`, `black/ivory field`, `gold skull`).
- Iteration 3: Calls `analyze_visual_evidence` on the Iron Ring Cartel (`burning castle tower`, `iron ring`, `spoked cart wheels`).

---

### 4. Bestiary & Creature Inspection
Questions requiring visual analysis of creature morphology:
```powershell
.\.venv\Scripts\python.exe main.py --query "Based on the visual plate of the Weeping Lurker, describe its physical appearance in detail."
```
*What happens:*
- The agent calls `analyze_visual_evidence` on `plate_08_creature_weeping_lurker.png`.
- It returns the creature's physical traits, stance, weeping visage, and color palette.

---

### 5. Multi-Hop Historical & Political Reasoning
Questions requiring connecting facts across multiple novels and wiki entries:
```powershell
.\.venv\Scripts\python.exe main.py --query "Which accord was ultimately won by the faction of which Ederon Fellgard is a member?"
```
*What happens:*
- Step 1: Searches for `Ederon Fellgard` to discover his allegiance.
- Step 2: Formulates a follow-up search for that faction's treaty and accords.
- Step 3: Synthesizes the connected outcome with citations.

---

## 🛡️ Live Resiliency & Rate-Limit Handling

When running against free-tier OpenRouter or high-traffic upstream providers, HTTP 429 (`ResourceExhausted`) or temporary upstream 5xx errors can occur. 

The CLI features built-in **Tenacity exponential backoff** (`api_utils.py` and `vision_utils.py`):
```text
Vision API returned error payload: Upstream error from Nvidia: ResourceExhausted: Worker local total request limit reached (29/16)
Retrying vision_utils.call_vision_api in 2 seconds as it raised RuntimeError...
```
- **Max Retries:** 5 attempts.
- **Backoff Schedule:** 2s ➔ 4s ➔ 8s ➔ 16s ➔ 32s.
- **Zero Crash Guarantee:** The agent pauses, waits for capacity to clear, retries automatically, and seamlessly continues reasoning without user intervention.

---

## 📜 Audit Log Inspection (`prompts_log.md`)

For transparency and competition compliance, **every query run via the CLI is automatically appended to `code/prompts_log.md`**.

Each log entry records:
- **Turn Number & Timestamp**.
- **User Question**.
- **Complete System Prompt** (collapsible markdown section).
- **Every Iterative Tool Call**: Action name, exact input query/arguments, and raw observation summary.
- **Final Synthesized Answer** with all citations.

To review the log:
```powershell
Get-Content code/prompts_log.md -Tail 50
```

---

## ❓ Troubleshooting & FAQs

| Issue | Cause | Solution |
|---|---|---|
| `OPENAI_API_KEY is not set` | Missing or empty key in `.env` | Add your OpenRouter/OpenAI key to `code/.env`. |
| `[EMPTY DOCUMENT]: contains no readable text` | Attempting to read a binary scanned PDF with `read_full_document` | The agent automatically falls back to vector OCR chunks or `analyze_visual_evidence`. |
| Unicode / Box-drawing artifacts in Windows PowerShell | PowerShell console encoding mismatch | `main.py` automatically reconfigures `sys.stdout` to UTF-8. If your console font is broken, switch terminal font to *Cascadia Code* or *Consolas*. |
| `No module named '...'` | Virtual environment not activated | Run `.\.venv\Scripts\Activate.ps1` before running `main.py`. |

