from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from .db import Database
from .openai_service import OpenAIService
from .pdf_ingest import read_pdf
from .schemas import PaperResult, SearchResponse


def cosine(a: list[float], b: list[float]) -> float:
    numerator = sum(x * y for x, y in zip(a, b, strict=False))
    denominator = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return numerator / denominator if denominator else 0.0


class LiteratureService:
    def __init__(self, db: Database, ai: OpenAIService, judge_count: int, batch_size: int):
        self.db = db
        self.ai = ai
        self.judge_count = judge_count
        self.batch_size = batch_size

    def index_folder(self, folder: Path) -> dict:
        folder = folder.resolve()
        if not folder.exists() or not folder.is_dir():
            raise ValueError(f"논문 폴더를 찾을 수 없습니다: {folder}")
        indexed = 0
        skipped = 0
        failed: list[dict[str, str]] = []
        for path in sorted(folder.rglob("*.pdf")):
            try:
                paper, chunks = read_pdf(path, folder)
                if self.db.get_hash(paper["file_path"]) == paper["file_hash"]:
                    skipped += 1
                    continue
                embeddings: list[list[float]] = []
                for offset in range(0, len(chunks), 32):
                    embeddings.extend(self.ai.embed(chunks[offset : offset + 32]))
                self.db.upsert_paper(paper, list(zip(chunks, embeddings, strict=True)))
                indexed += 1
            except Exception as exc:  # keep bulk indexing resilient
                failed.append({"file": str(path), "error": str(exc)})
        return {
            "indexed": indexed,
            "skipped": skipped,
            "failed": failed,
            "total_papers": self.db.count_papers(),
        }

    def search(self, query: str, k: int) -> SearchResponse:
        corpus = self.db.load_corpus()
        if not corpus:
            raise ValueError("색인된 논문이 없습니다. 먼저 논문 폴더를 색인해 주세요.")
        protocol = self.ai.create_protocol(query)
        query_embedding = self.ai.embed([query])[0]
        for paper in corpus:
            ranked_chunks = sorted(
                (
                    (cosine(query_embedding, chunk["embedding"]), chunk["content"])
                    for chunk in paper["chunks"]
                ),
                reverse=True,
            )
            paper["similarity"] = ranked_chunks[0][0] if ranked_chunks else 0.0
            paper["evidence"] = "\n---\n".join(text for _, text in ranked_chunks[:2])

        all_judgments: dict[int, list] = {int(paper["id"]): [] for paper in corpus}
        for pass_no in range(1, self.judge_count + 1):
            for offset in range(0, len(corpus), self.batch_size):
                batch = corpus[offset : offset + self.batch_size]
                judged = self.ai.judge(query, protocol, batch, pass_no)
                for item in judged.judgments:
                    all_judgments[item.paper_id].append(item)

        prepared: list[dict] = []
        for paper in corpus:
            judgments = all_judgments[int(paper["id"])]
            includes = [item for item in judgments if item.decision == "include"]
            passed = bool(includes)  # recall-first aggregation from the source deck
            llm_score = sum(item.relevance_score for item in judgments) / max(len(judgments), 1)
            final_score = 0.45 * max(0.0, float(paper["similarity"])) + 0.55 * (llm_score / 100)
            reasons = [item.reason for item in (includes or judgments)]
            matched = list(dict.fromkeys(x for item in judgments for x in item.matched_criteria))[:8]
            failed = list(dict.fromkeys(x for item in judgments for x in item.failed_criteria))[:8]
            quotes = [item.evidence_quote for item in judgments if item.evidence_quote]
            vote_counts = Counter(item.decision for item in judgments)
            agreement = (
                "합의"
                if len(vote_counts) <= 1
                else f"불일치 · 포함 {vote_counts['include']} / 배제 {vote_counts['exclude']}"
            )
            prepared.append(
                {
                    "paper": paper,
                    "passed": passed,
                    "llm_score": llm_score,
                    "final_score": final_score,
                    "reason": " / ".join(dict.fromkeys(reasons)),
                    "matched": matched,
                    "failed": failed,
                    "quote": quotes[0] if quotes else "",
                    "agreement": agreement,
                }
            )

        # Exact top-k is returned as requested; screening status remains visible and never hidden.
        prepared.sort(key=lambda item: (item["passed"], item["final_score"]), reverse=True)
        selected_ids = {int(item["paper"]["id"]) for item in prepared[: min(k, len(prepared))]}
        results: list[PaperResult] = []
        selected_rank = 0
        for item in prepared:
            paper = item["paper"]
            is_selected = int(paper["id"]) in selected_ids
            if is_selected:
                selected_rank += 1
            reason = item["reason"]
            if not is_selected:
                reason = (
                    f"최종 상위 {k}개에 들지 못했습니다. "
                    + (reason or "질문과의 상대적 관련성이 선택 논문보다 낮았습니다.")
                )
            elif not item["passed"]:
                reason = "요청한 k개를 채우기 위한 저신뢰 결과입니다. " + reason
            results.append(
                PaperResult(
                    paper_id=int(paper["id"]),
                    title=paper["title"],
                    authors=paper["authors"],
                    year=paper["year"],
                    field=paper["field"],
                    file_path=paper["file_path"],
                    selected=is_selected,
                    passed_screening=item["passed"],
                    rank=selected_rank if is_selected else None,
                    similarity=round(float(paper["similarity"]), 4),
                    llm_score=round(float(item["llm_score"]), 1),
                    final_score=round(float(item["final_score"]), 4),
                    reason=reason,
                    matched_criteria=item["matched"],
                    failed_criteria=item["failed"],
                    evidence_quote=item["quote"],
                    judge_agreement=item["agreement"],
                )
            )
        selected = sorted((r for r in results if r.selected), key=lambda r: r.rank or 999)
        excluded = sorted((r for r in results if not r.selected), key=lambda r: r.final_score, reverse=True)
        warning = None
        eligible_count = sum(1 for item in prepared if item["passed"])
        if eligible_count < min(k, len(prepared)):
            warning = (
                f"독립 판정에서 포함된 논문은 {eligible_count}개뿐이어서 "
                "나머지는 저신뢰 상위 결과로 채웠습니다."
            )
        payload = {
            "protocol": protocol.model_dump(),
            "requested_k": k,
            "selected": [item.model_dump() for item in selected],
            "excluded": [item.model_dump() for item in excluded],
            "total_papers": len(corpus),
            "warning": warning,
        }
        run_id = self.db.save_run(query, k, protocol.model_dump(), payload)
        return SearchResponse(run_id=run_id, **payload)

