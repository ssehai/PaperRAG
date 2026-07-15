from __future__ import annotations

import argparse
import json
from pathlib import Path

import uvicorn

from .config import Settings
from .db import Database
from .openai_service import OpenAIService
from .service import LiteratureService


def build_service() -> LiteratureService:
    cfg = Settings.load()
    return LiteratureService(
        Database(cfg.database_path),
        OpenAIService(cfg.openai_api_key, cfg.openai_model, cfg.embedding_model),
        cfg.judge_count,
        cfg.judge_batch_size,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="LitRAG local service")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Start the local API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=8000, type=int)
    index = sub.add_parser("index", help="Index PDFs from a folder")
    index.add_argument("folder", nargs="?", default=None)
    args = parser.parse_args()
    if args.command == "serve":
        uvicorn.run("lit_rag.api:app", host=args.host, port=args.port, reload=True)
    else:
        folder = Path(args.folder).expanduser() if args.folder else Settings.load().paper_dir
        print(json.dumps(build_service().index_folder(folder), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

