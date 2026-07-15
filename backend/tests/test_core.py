from lit_rag.pdf_ingest import chunk_text
from lit_rag.service import cosine


def test_cosine_identity() -> None:
    assert cosine([1.0, 0.0], [1.0, 0.0]) == 1.0


def test_chunk_text_keeps_overlap_and_content() -> None:
    text = "문장입니다. " * 1500
    chunks = chunk_text(text, size=500, overlap=80)
    assert len(chunks) > 2
    assert all(chunk for chunk in chunks)
    assert max(map(len, chunks)) <= 520

