from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    embedding_model: str
    paper_dir: Path
    database_path: Path
    frontend_origin: str
    judge_count: int
    judge_batch_size: int

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv()
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
            embedding_model=os.getenv(
                "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
            ),
            paper_dir=Path(os.getenv("PAPER_DIR", "../papers")).resolve(),
            database_path=Path(
                os.getenv("DATABASE_PATH", "./data/lit_rag.db")
            ).resolve(),
            frontend_origin=os.getenv(
                "FRONTEND_ORIGIN", "http://localhost:5173"
            ),
            judge_count=max(1, int(os.getenv("JUDGE_COUNT", "2"))),
            judge_batch_size=max(1, int(os.getenv("JUDGE_BATCH_SIZE", "10"))),
        )

