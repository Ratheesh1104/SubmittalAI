"""BGE cross-encoder reranker."""

from __future__ import annotations

from sentence_transformers import CrossEncoder

from models.retrieval_models import SearchCandidate


class BGECrossEncoder:

    def __init__(self, model_name: str = "BAAI/bge-reranker-base") -> None:
        self.model = CrossEncoder(model_name, device="cpu")

    def rerank(
        self,
        query: str,
        candidates: list[SearchCandidate],
        top_k: int = 5,
    ) -> list[SearchCandidate]:
        if not candidates:
            return []

        pairs = [(query, c.text) for c in candidates]
        scores = self.model.predict(pairs)
        for candidate, score in zip(candidates, scores):
            candidate.rerank_score = float(score)

        candidates.sort(key=lambda x: x.rerank_score, reverse=True)
        return candidates[:top_k]
