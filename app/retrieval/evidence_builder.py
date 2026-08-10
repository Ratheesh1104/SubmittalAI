"""Neighbor chunk expansion into page-tagged evidence results."""

from __future__ import annotations

from models.retrieval_models import RetrievalResult, SearchCandidate
from retrieval.page_context import tag_page
from vectordb.chroma_indexer import ChromaIndexer


class EvidenceBuilder:

    def __init__(self, chroma: ChromaIndexer, window: int = 2) -> None:
        self.chroma = chroma
        self.window = window

    def build(self, candidates: list[SearchCandidate]) -> list[RetrievalResult]:
        evidence: list[RetrievalResult] = []

        for candidate in candidates:
            neighbors = self.chroma.get_neighbor_chunks(
                document_id=candidate.document_id,
                chunk_index=candidate.chunk_index,
                window=self.window,
            )

            segments: list[str] = []
            seen_pages: set[int] = set()
            for chunk in neighbors:
                page = int(chunk["metadata"]["page_number"])
                if page in seen_pages:
                    continue
                seen_pages.add(page)
                segments.append(tag_page(page, chunk["text"]))

            if not segments:
                segments.append(tag_page(candidate.page_number, candidate.text))

            merged_text = "\n\n".join(segments)
            score = max(
                candidate.rerank_score,
                candidate.final_score,
                candidate.vector_score,
                candidate.bm25_score,
            )
            evidence.append(
                RetrievalResult(
                    chunk_id=candidate.chunk_id,
                    chunk_index=candidate.chunk_index,
                    document_id=candidate.document_id,
                    document_type=candidate.document_type,
                    page_number=candidate.page_number,
                    parent_id=candidate.parent_id,
                    text=merged_text,
                    score=float(score),
                )
            )

        evidence.sort(key=lambda x: x.score, reverse=True)
        return evidence
