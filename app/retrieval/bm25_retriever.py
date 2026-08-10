"""BM25 lexical retriever."""

from __future__ import annotations

from typing import List

from rank_bm25 import BM25Okapi

from models.retrieval_models import SearchCandidate
from retrieval.base_retriever import BaseRetriever


class BM25Retriever(BaseRetriever):

    def __init__(self) -> None:
        self._bm25: BM25Okapi | None = None
        self._chunks: List[dict] = []

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return text.lower().split()

    def build_index(self, chunks: List[dict]) -> None:
        self._chunks = chunks
        tokenized = [self._tokenize(c["text"]) for c in chunks]
        self._bm25 = BM25Okapi(tokenized)

    def search(
        self,
        query: str,
        top_k: int = 10,
        document_id: str | None = None,
        document_type: str | None = None,
    ) -> List[SearchCandidate]:
        if self._bm25 is None:
            raise RuntimeError("BM25 index has not been built.")

        query_tokens = self._tokenize(query)
        scores = self._bm25.get_scores(query_tokens)
        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)

        results: List[SearchCandidate] = []
        for index, score in ranked:
            chunk = self._chunks[index]
            if document_id and chunk.get("document_id") != document_id:
                continue
            if document_type and chunk.get("document_type") != document_type:
                continue
            results.append(
                SearchCandidate(
                    chunk_id=chunk["chunk_id"],
                    chunk_index=chunk["chunk_index"],
                    document_id=chunk["document_id"],
                    document_type=chunk["document_type"],
                    page_number=chunk["page_number"],
                    parent_id=chunk["parent_id"],
                    text=chunk["text"],
                    bm25_score=float(score),
                )
            )
            if len(results) >= top_k:
                break
        return results
