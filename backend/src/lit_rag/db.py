from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL UNIQUE,
    file_hash TEXT NOT NULL,
    title TEXT NOT NULL,
    authors TEXT NOT NULL DEFAULT '',
    year INTEGER,
    field TEXT NOT NULL DEFAULT 'unclassified',
    abstract TEXT NOT NULL DEFAULT '',
    full_text TEXT NOT NULL,
    indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding TEXT NOT NULL,
    UNIQUE(paper_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS search_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    requested_k INTEGER NOT NULL,
    protocol_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def count_papers(self) -> int:
        with self.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0])

    def get_hash(self, file_path: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT file_hash FROM papers WHERE file_path = ?", (file_path,)
            ).fetchone()
        return str(row[0]) if row else None

    def upsert_paper(self, paper: dict, chunks: list[tuple[str, list[float]]]) -> int:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO papers
                    (file_path, file_hash, title, authors, year, field, abstract, full_text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(file_path) DO UPDATE SET
                    file_hash=excluded.file_hash,
                    title=excluded.title,
                    authors=excluded.authors,
                    year=excluded.year,
                    field=excluded.field,
                    abstract=excluded.abstract,
                    full_text=excluded.full_text,
                    indexed_at=CURRENT_TIMESTAMP
                """,
                (
                    paper["file_path"],
                    paper["file_hash"],
                    paper["title"],
                    paper["authors"],
                    paper["year"],
                    paper["field"],
                    paper["abstract"],
                    paper["full_text"],
                ),
            )
            paper_id = int(
                conn.execute(
                    "SELECT id FROM papers WHERE file_path = ?", (paper["file_path"],)
                ).fetchone()[0]
            )
            conn.execute("DELETE FROM chunks WHERE paper_id = ?", (paper_id,))
            conn.executemany(
                "INSERT INTO chunks (paper_id, chunk_index, content, embedding) VALUES (?, ?, ?, ?)",
                [
                    (paper_id, index, content, json.dumps(embedding))
                    for index, (content, embedding) in enumerate(chunks)
                ],
            )
        return paper_id

    def load_corpus(self) -> list[dict]:
        with self.connect() as conn:
            paper_rows = conn.execute("SELECT * FROM papers ORDER BY id").fetchall()
            chunk_rows = conn.execute(
                "SELECT paper_id, chunk_index, content, embedding FROM chunks ORDER BY paper_id, chunk_index"
            ).fetchall()
        grouped: dict[int, list[dict]] = {}
        for row in chunk_rows:
            grouped.setdefault(int(row["paper_id"]), []).append(
                {
                    "content": row["content"],
                    "embedding": json.loads(row["embedding"]),
                }
            )
        return [{**dict(row), "chunks": grouped.get(int(row["id"]), [])} for row in paper_rows]

    def save_run(self, query: str, k: int, protocol: dict, result: dict) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO search_runs (query, requested_k, protocol_json, result_json) VALUES (?, ?, ?, ?)",
                (query, k, json.dumps(protocol), json.dumps(result)),
            )
            return int(cursor.lastrowid)

