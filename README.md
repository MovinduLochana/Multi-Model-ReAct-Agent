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

## 🚀 Running the Multimodal Modules

### 1. Ingest Scanned Documents & Summarize Images (`ingestion_v3.py`)
Indexes clean text, OCR-extracted scanned PDFs, and VLM-generated visual descriptions:
```powershell
.\.venv\Scripts\python.exe ingestion_v3.py --reset
```
*Options:*
- `--reset`: Clears existing vectors and re-indexes.
- `--skip-images`: Skips calling the Vision API for images if only updating document texts.

### 2. Run the Interactive Multimodal CLI (`main.py`)
Launch the interactive terminal with conversational memory:
```powershell
.\.venv\Scripts\python.exe main.py
```
*Commands inside CLI:*
- `clear`: Reset conversational memory context.
- `exit` or `q`: Quit the session.

### 3. Non-Interactive Query Mode
Run single evaluation questions directly from the terminal:
```powershell
# Visual Question (Heraldic Banner)
.\.venv\Scripts\python.exe main.py --query "What is the central emblem on the banner of House Morvain?"

# Visual Question (Character Portrait)
.\.venv\Scripts\python.exe main.py --query "In the portrait of Ignatz Ashgrove the Oathless, what object are they holding?"

# Multi-hop Lore Question
.\.venv\Scripts\python.exe main.py --query "Which accord was ultimately won by the faction of which Ederon Fellgard is a member?"
```

---

## 🛠️ Tool Registry Breakdown

1. **`search_ashen_archives(query: str, category: Optional[str] = None)`**:
   - Vector similarity search across `chronicles`, `codex`, `wiki`, `ephemera`, and `visuals`.
2. **`read_full_document(filename: str)`**:
   - Reads unchunked text for complete context. Features fuzzy string suggestions if a typo occurs.
3. **`analyze_visual_evidence(image_filename: str, specific_question: str)`**:
   - Multimodal tool that inspects real image plates, portraits, heraldic banners, and artifact engravings using a Vision-Language Model.
