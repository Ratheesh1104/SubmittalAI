"""Expand child hits to parent document context."""

from __future__ import annotations

from models.retrieval_models import SearchCandidate
from storage.interfaces import ParentStore
from storage.lru_parent_cache import LRUParentCache


class ParentRetriever:

    def __init__(
        self,
        parent_store: ParentStore,
        cache: LRUParentCache | None = None,
    ) -> None:
        self._store = parent_store
        self._cache = cache or LRUParentCache()

    def expand(self, candidates: list[SearchCandidate]) -> list[SearchCandidate]:
        expanded: list[SearchCandidate] = []
        seen_parents: set[str] = set()

        for candidate in candidates:
            if candidate.parent_id in seen_parents:
                continue
            parent = self._cache.get(candidate.parent_id)
            if parent is None:
                parent = self._store.get(candidate.parent_id)
                if parent is None:
                    expanded.append(candidate)
                    continue
                self._cache.put(parent)

            seen_parents.add(candidate.parent_id)
            expanded.append(
                SearchCandidate(
                    chunk_id=candidate.chunk_id,
                    chunk_index=candidate.chunk_index,
                    document_id=candidate.document_id,
                    document_type=candidate.document_type,
                    page_number=parent.page_start,
                    parent_id=candidate.parent_id,
                    text=parent.content,
                    bm25_score=candidate.bm25_score,
                    vector_score=candidate.vector_score,
                    rerank_score=candidate.rerank_score,
                    final_score=candidate.final_score,
                )
            )
        return expanded
