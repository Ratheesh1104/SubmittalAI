"""Retrieval pipeline data models."""

from __future__ import annotations

from pydantic import BaseModel


class SearchCandidate(BaseModel):
    chunk_id: str
    chunk_index: int
    document_id: str
    document_type: str
    page_number: int
    parent_id: str
    text: str
    bm25_score: float = 0.0
    vector_score: float = 0.0
    rerank_score: float = 0.0
    final_score: float = 0.0


class RetrievalResult(BaseModel):
    chunk_id: str
    chunk_index: int
    document_id: str
    document_type: str
    page_number: int
    parent_id: str
    text: str
    score: float
