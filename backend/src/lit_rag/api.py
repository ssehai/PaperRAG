from __future__ import annotations

import asyncio
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings
from .db import Database
from .openai_service import OpenAIService
from .schemas import IndexRequest, IndexResponse, SearchRequest, SearchResponse
from .service import LiteratureService


@lru_cache
def settings() -> Settings:
    return Settings.load()


@lru_cache
def literature_service() -> LiteratureService:
    cfg = settings()
    return LiteratureService(
        Database(cfg.database_path),
        OpenAIService(cfg.openai_api_key, cfg.openai_model, cfg.embedding_model),
        cfg.judge_count,
        cfg.judge_batch_size,
    )


app = FastAPI(title="LitRAG API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    cfg = settings()
    db = Database(cfg.database_path)
    return {
        "status": "ok",
        "papers": db.count_papers(),
        "api_key_configured": bool(cfg.openai_api_key),
        "paper_dir": str(cfg.paper_dir),
    }


@app.post("/api/index", response_model=IndexResponse)
async def index_papers(request: IndexRequest) -> IndexResponse:
    folder = Path(request.folder).expanduser() if request.folder else settings().paper_dir
    try:
        result = await asyncio.to_thread(literature_service().index_folder, folder)
        return IndexResponse(**result)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    try:
        return await asyncio.to_thread(
            literature_service().search, request.query.strip(), request.k
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

