# ==============================================================================
# Ashen Era Lore Master - FastAPI Backend
# Provides Server-Sent Events (SSE) streaming for LangGraph agent reasoning steps,
# Knowledge Graph exploration, and high-resolution Plate image serving.
# ==============================================================================

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

import config
import llm_setup
from agent import run_agent_stream
from graph_builder import get_knowledge_graph
from tools import read_full_document

app = FastAPI(
    title="Ashen Era Lore Master API",
    version="1.0.0",
    description="Production API powering the Chief Archivist Agent for the SLIIT Codefest 2026 AI Challenge",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PLATE_REGEX = re.compile(r"(plate_[a-zA-Z0-9_\-]+\.png|atmo_[a-zA-Z0-9_\-]+\.png)", re.IGNORECASE)

PLATE_CACHE: Dict[str, Path] = {}


def _index_plate_images():
    base_dir = Path(__file__).resolve().parent.parent
    search_dirs = [
        base_dir / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "wiki" / "images",
        base_dir / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "codex" / "images",
        base_dir / "Ashen_Era_Archive" / "Ashen_Era_Archive" / "images",
        base_dir / "code",
    ]
    for directory in search_dirs:
        if directory.exists():
            for img_path in directory.glob("*.png"):
                PLATE_CACHE[img_path.name.lower()] = img_path


_index_plate_images()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    query: str
    conversation_history: Optional[List[ChatMessage]] = None
    max_iterations: Optional[int] = config.MAX_AGENT_ITERATIONS


@app.get("/api/health")
async def health_check():
    import service_state
    return {
        "status": "healthy",
        "services": service_state.get_service_state(),
        "llm_model": config.LLM_MODEL,
        "vision_model": config.VISION_MODEL,
        "plates_indexed": len(PLATE_CACHE),
    }


class ServiceUpdateRequest(BaseModel):
    master_mode: Optional[str] = None
    service: Optional[str] = None
    mode: Optional[str] = None
    auto_sync: Optional[bool] = True


@app.get("/api/services")
async def get_services():
    """Returns current active modes for vector_db, embeddings, and knowledge_graph."""
    import service_state
    return service_state.get_service_state()


@app.post("/api/services")
async def update_services(req: ServiceUpdateRequest):
    """Updates master mode ('cloud' or 'local') or individual service mode."""
    import service_state
    if req.master_mode:
        if req.master_mode not in ("cloud", "local"):
            raise HTTPException(status_code=400, detail="master_mode must be 'cloud' or 'local'")
        state = service_state.set_master_mode(req.master_mode)
        return state

    if req.service and req.mode:
        if req.service not in ("vector_db", "embeddings", "knowledge_graph"):
            raise HTTPException(status_code=400, detail="Invalid service name")
        if req.mode not in ("cloud", "local"):
            raise HTTPException(status_code=400, detail="mode must be 'cloud' or 'local'")
        state = service_state.set_service_mode(
            req.service,
            req.mode,
            auto_sync_embeddings=bool(req.auto_sync),
        )
        return state

    raise HTTPException(status_code=400, detail="Provide either 'master_mode' or both 'service' and 'mode'")



@app.get("/api/graph")
async def get_knowledge_graph(
    entity: Optional[str] = Query(None, description="Filter subgraph by entity name"),
    depth: int = Query(1, ge=1, le=3, description="Subgraph traversal depth"),
):
    kg_path = config.KG_PERSIST_PATH
    if not kg_path.exists():
        get_knowledge_graph()

    with open(kg_path, "r", encoding="utf-8") as f:
        graph_data = json.load(f)

    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if entity:
        entity_lower = entity.lower().strip()
        matched_ids = {n["id"] for n in nodes if entity_lower in n["id"].lower()}
        if not matched_ids:
            return {"nodes": [], "edges": [], "total_nodes": len(nodes), "total_edges": len(edges)}

        visited = set(matched_ids)
        current_layer = set(matched_ids)

        for _ in range(depth):
            next_layer = set()
            for edge in edges:
                src, tgt = edge.get("source"), edge.get("target")
                if src in current_layer and tgt not in visited:
                    visited.add(tgt)
                    next_layer.add(tgt)
                elif tgt in current_layer and src not in visited:
                    visited.add(src)
                    next_layer.add(src)
            current_layer = next_layer

        filtered_nodes = [n for n in nodes if n["id"] in visited]
        filtered_edges = [
            e for e in edges if e.get("source") in visited and e.get("target") in visited
        ]
        return {
            "nodes": filtered_nodes,
            "edges": filtered_edges,
            "total_nodes": len(filtered_nodes),
            "total_edges": len(filtered_edges),
        }

    return {
        "nodes": nodes,
        "edges": edges,
        "total_nodes": len(nodes),
        "total_edges": len(edges),
    }


@app.get("/api/plates/{filename}")
async def get_plate_image(filename: str):
    key = filename.lower().strip()
    img_path = PLATE_CACHE.get(key)
    if not img_path or not img_path.exists():
        _index_plate_images()
        img_path = PLATE_CACHE.get(key)

    if not img_path or not img_path.exists():
        raise HTTPException(status_code=404, detail=f"Plate image '{filename}' not found.")

    return FileResponse(img_path, media_type="image/png")


@app.get("/api/documents/{filename}")
async def get_document_content(filename: str):
    result = read_full_document.invoke({"filename": filename})
    if result.startswith("Error:"):
        raise HTTPException(status_code=404, detail=result)
    return {"filename": filename, "content": result}


@app.post("/api/chat")
async def chat_stream(req: ChatRequest):
    history: List[BaseMessage] = []
    if req.conversation_history:
        for msg in req.conversation_history:
            if msg.role == "user":
                history.append(HumanMessage(content=msg.content))
            elif msg.role == "assistant":
                history.append(AIMessage(content=msg.content))

    async def event_generator():
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()

        def background_worker():
            try:
                for event in run_agent_stream(
                    question=req.query,
                    conversation_history=history,
                    max_iterations=req.max_iterations or config.MAX_AGENT_ITERATIONS,
                ):
                    if event.get("type") == "OBSERVATION":
                        content = str(event.get("content", ""))
                        plates = list(set(PLATE_REGEX.findall(content)))
                        if plates:
                            event["plate_images"] = plates

                    loop.call_soon_threadsafe(queue.put_nowait, event)
            except Exception as exc:
                loop.call_soon_threadsafe(
                    queue.put_nowait, {"type": "ERROR", "message": str(exc)}
                )
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, {"type": "DONE"})

        loop.run_in_executor(None, background_worker)

        while True:
            item = await queue.get()
            if item.get("type") == "DONE":
                yield "data: {\"type\": \"done\"}\n\n"
                break
            yield f"data: {json.dumps(item)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    import uvicorn
    print("Starting Ashen Era Lore Master API on http://127.0.0.1:8000 ...")
    uvicorn.run("api:app", host="127.0.0.1", port=8000, reload=False)