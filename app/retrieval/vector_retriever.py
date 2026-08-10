"""Chroma vector retriever."""

from __future__ import annotations

from typing import List

from embeddings.embedder import Embedder
from models.retrieval_models import SearchCandidate
from retrieval.base_retriever import BaseRetriever
from vectordb.chroma_indexer import ChromaIndexer


class VectorRetriever(BaseRetriever):

    def __init__(self, chroma: ChromaIndexer, embedder: Embedder) -> None:
        self.chroma = chroma
        self.embedder = embedder

    def build_index(self, chunks: List[dict]) -> None:
        return

    def _build_where(
        self,
        document_id: str | None,
        document_type: str | None,
    ) -> dict | None:
        clauses = []
        if document_id:
            clauses.append({"document_id": document_id})
        if document_type:
            clauses.append({"document_type": document_type})
        if not clauses:
            return None
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    def search(
        self,
        query: str,
        top_k: int = 10,
        document_id: str | None = None,
        document_type: str | None = None,
    ) -> List[SearchCandidate]:
        embedding = self.embedder.encode([query])[0]
        where = self._build_where(document_id, document_type)
        result = self.chroma.query(embedding.tolist(), top_k, where=where)

        if not result["ids"] or not result["ids"][0]:
            return []

        results: List[SearchCandidate] = []
        for doc_id, doc, meta, dist in zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        ):
            results.append(
                SearchCandidate(
                    chunk_id=doc_id,
                    chunk_index=meta["chunk_index"],
                    document_id=meta["document_id"],
                    document_type=meta["document_type"],
                    page_number=meta["page_number"],
                    parent_id=meta["parent_id"],
                    text=doc,
                    vector_score=1.0 - float(dist),
                )
            )
        return results
