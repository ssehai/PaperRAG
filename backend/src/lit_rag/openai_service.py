from __future__ import annotations

from openai import OpenAI

from .schemas import JudgeBatch, Protocol, ProtocolDraft


class OpenAIService:
    def __init__(self, api_key: str, model: str, embedding_model: str):
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY가 설정되지 않았습니다.")
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        result = self.client.embeddings.create(
            model=self.embedding_model,
            input=texts,
            encoding_format="float",
        )
        return [item.embedding for item in result.data]

    def create_protocol(self, query: str) -> Protocol:
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You design a concise, reproducible systematic literature review protocol "
                        "for computer-science research. Primary screening must be answerable from title/abstract. "
                        "Secondary screening may require full-text evidence. Keep each criterion atomic and testable. "
                        "Write all criteria in the language used by the researcher."
                    ),
                },
                {"role": "user", "content": query},
            ],
            text_format=ProtocolDraft,
        )
        draft = response.output_parsed
        if draft is None:
            raise RuntimeError("프로토콜 구조화 출력에 실패했습니다.")
        return Protocol(research_question=query, **draft.model_dump())

    def judge(self, query: str, protocol: Protocol, papers: list[dict], pass_no: int) -> JudgeBatch:
        compact_papers = "\n\n".join(
            (
                f"PAPER_ID: {paper['id']}\n"
                f"TITLE: {paper['title']}\n"
                f"FIELD: {paper['field']}\n"
                f"ABSTRACT: {paper['abstract'][:2800]}\n"
                f"RETRIEVED_EVIDENCE: {paper['evidence'][:1800]}"
            )
            for paper in papers
        )
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "Act as an independent systematic-review screener. Judge every PAPER_ID exactly once. "
                        "Use only supplied text; never invent evidence. Prefer recall: include when evidence is "
                        "insufficient to confidently exclude. Give a concise reason tied to the protocol, and copy "
                        "a short exact evidence quote when possible. Reasons must use the researcher's language. "
                        f"This is independent judgment pass {pass_no}; do not assume another judge's answer."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"RESEARCH QUESTION:\n{query}\n\n"
                        f"PROTOCOL:\n{protocol.model_dump_json(indent=2)}\n\n"
                        f"PAPERS:\n{compact_papers}"
                    ),
                },
            ],
            text_format=JudgeBatch,
        )
        parsed = response.output_parsed
        if parsed is None:
            raise RuntimeError("논문 판정 구조화 출력에 실패했습니다.")
        expected = {paper["id"] for paper in papers}
        actual = {item.paper_id for item in parsed.judgments}
        if expected != actual:
            raise RuntimeError("LLM 판정 결과의 논문 ID가 입력과 일치하지 않습니다.")
        return parsed

