"""Hybrid BM25 + vector retrieval with RRF fusion."""

from __future__ import annotations

from typing import Dict, List

from models.retrieval_models import SearchCandidate
from retrieval.base_retriever import BaseRetriever


class HybridRetriever:

    def __init__(
        self,
        bm25: BaseRetriever,
        vector: BaseRetriever,
        bm25_weight: float = 1.0,
        vector_weight: float = 1.0,
        rrf_k: int = 60,
    ) -> None:
        self.bm25 = bm25
        self.vector = vector
        self.bm25_weight = bm25_weight
        self.vector_weight = vector_weight
        self.rrf_k = rrf_k

    def search(
        self,
        query: str,
        top_k: int = 20,
        document_id: str | None = None,
        document_type: str | None = None,
    ) -> List[SearchCandidate]:
        bm25_results = self.bm25.search(
            query, top_k, document_id=document_id, document_type=document_type
        )
        vector_results = self.vector.search(
            query, top_k, document_id=document_id, document_type=document_type
        )

        rrf_scores: Dict[str, float] = {}
        candidate_map: Dict[str, SearchCandidate] = {}

        for rank, cand in enumerate(bm25_results):
            score = self.bm25_weight * (1 / (self.rrf_k + rank + 1))
            rrf_scores[cand.chunk_id] = rrf_scores.get(cand.chunk_id, 0.0) + score
            candidate_map[cand.chunk_id] = cand
            cand.final_score = rrf_scores[cand.chunk_id]

        for rank, cand in enumerate(vector_results):
            score = self.vector_weight * (1 / (self.rrf_k + rank + 1))
            rrf_scores[cand.chunk_id] = rrf_scores.get(cand.chunk_id, 0.0) + score
            if cand.chunk_id in candidate_map:
                existing = candidate_map[cand.chunk_id]
                cand.bm25_score = existing.bm25_score
            candidate_map[cand.chunk_id] = cand
            cand.final_score = rrf_scores[cand.chunk_id]

        merged = list(candidate_map.values())
        merged.sort(key=lambda x: x.final_score, reverse=True)
        return merged[:top_k]
