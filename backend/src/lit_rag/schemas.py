from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Protocol(BaseModel):
    research_question: str
    search_terms: list[str]
    primary_inclusion_criteria: list[str]
    primary_exclusion_criteria: list[str]
    secondary_inclusion_criteria: list[str]
    secondary_exclusion_criteria: list[str]


class ProtocolDraft(BaseModel):
    search_terms: list[str] = Field(min_length=1, max_length=12)
    primary_inclusion_criteria: list[str] = Field(min_length=1, max_length=8)
    primary_exclusion_criteria: list[str] = Field(min_length=1, max_length=8)
    secondary_inclusion_criteria: list[str] = Field(min_length=1, max_length=8)
    secondary_exclusion_criteria: list[str] = Field(min_length=1, max_length=8)


class JudgeDecision(BaseModel):
    paper_id: int
    decision: Literal["include", "exclude"]
    relevance_score: int = Field(ge=0, le=100)
    matched_criteria: list[str] = Field(default_factory=list, max_length=6)
    failed_criteria: list[str] = Field(default_factory=list, max_length=6)
    reason: str
    evidence_quote: str = ""


class JudgeBatch(BaseModel):
    judgments: list[JudgeDecision]


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=3000)
    k: int = Field(default=5, ge=1, le=50)


class PaperResult(BaseModel):
    paper_id: int
    title: str
    authors: str
    year: int | None
    field: str
    file_path: str
    selected: bool
    passed_screening: bool
    rank: int | None
    similarity: float
    llm_score: float
    final_score: float
    reason: str
    matched_criteria: list[str]
    failed_criteria: list[str]
    evidence_quote: str
    judge_agreement: str


class SearchResponse(BaseModel):
    run_id: int
    protocol: Protocol
    requested_k: int
    selected: list[PaperResult]
    excluded: list[PaperResult]
    total_papers: int
    warning: str | None = None


class IndexRequest(BaseModel):
    folder: str | None = None


class IndexResponse(BaseModel):
    indexed: int
    skipped: int
    failed: list[dict[str, str]]
    total_papers: int

