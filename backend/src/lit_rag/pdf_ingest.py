from __future__ import annotations

import hashlib
import re
from pathlib import Path

from pypdf import PdfReader


def _clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_abstract(text: str) -> str:
    match = re.search(
        r"\babstract\b\s*[:.-]?\s*(.{200,5000}?)(?=\n\s*(?:1\.?\s+)?(?:introduction|keywords?)\b)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        return _clean(match.group(1))[:5000]
    return _clean(text[:3500])


def _guess_year(text: str) -> int | None:
    years = re.findall(r"\b(?:19|20)\d{2}\b", text[:5000])
    return int(years[0]) if years else None


def chunk_text(text: str, size: int = 4200, overlap: int = 500) -> list[str]:
    if len(text) <= size:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
            if boundary > start + size // 2:
                end = boundary + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [chunk for chunk in chunks if chunk]


def read_pdf(path: Path, corpus_root: Path) -> tuple[dict, list[str]]:
    raw = path.read_bytes()
    reader = PdfReader(path)
    text = _clean("\n\n".join(page.extract_text() or "" for page in reader.pages))
    if len(text) < 200:
        raise ValueError("PDF에서 검색 가능한 텍스트를 충분히 추출하지 못했습니다.")
    metadata = reader.metadata or {}
    title = _clean(str(metadata.get("/Title") or ""))
    if not title or title.lower() in {"untitled", "unknown"}:
        title = path.stem.replace("_", " ").replace("-", " ")
    authors = _clean(str(metadata.get("/Author") or ""))
    try:
        relative = path.resolve().relative_to(corpus_root.resolve())
        field = relative.parts[0] if len(relative.parts) > 1 else "unclassified"
    except ValueError:
        field = path.parent.name or "unclassified"
    abstract = _extract_abstract(text)
    paper = {
        "file_path": str(path.resolve()),
        "file_hash": hashlib.sha256(raw).hexdigest(),
        "title": title[:1000],
        "authors": authors[:1000],
        "year": _guess_year(text),
        "field": field,
        "abstract": abstract,
        "full_text": text,
    }
    return paper, chunk_text(text)

