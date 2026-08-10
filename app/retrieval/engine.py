"""Main retrieval orchestrator."""

from __future__ import annotations

from models.retrieval_models import RetrievalResult
from retrieval.config import RetrievalConfig
from retrieval.evidence_builder import EvidenceBuilder
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.parent_retriever import ParentRetriever
from retrieval.query_processor import QueryProcessor
from retrieval.reranker import BGECrossEncoder
from vectordb.chroma_indexer import ChromaIndexer


class RetrievalEngine:

    def __init__(
        self,
        hybrid_retriever: HybridRetriever,
        chroma: ChromaIndexer,
        reranker: BGECrossEncoder,
        parent_retriever: ParentRetriever,
        config: RetrievalConfig,
    ) -> None:
        self.query_processor = QueryProcessor()
        self.hybrid_retriever = hybrid_retriever
        self.reranker = reranker
        self.parent_retriever = parent_retriever
        self.evidence_builder = EvidenceBuilder(chroma)
        self.config = config

    def search(
        self,
        query: str,
        document_id: str | None = None,
        document_type: str | None = None,
        expand_parent: bool = True,
    ) -> list[RetrievalResult]:
        processed = self.query_processor.process(query)
        candidates = self.hybrid_retriever.search(
            processed,
            top_k=self.config.hybrid_top_k,
            document_id=document_id,
            document_type=document_type,
        )
        reranked = self.reranker.rerank(
            processed,
            candidates,
            top_k=self.config.rerank_top_k,
        )
        if expand_parent:
            reranked = self.parent_retriever.expand(reranked)
        return self.evidence_builder.build(reranked)

    def search_multi(
        self,
        queries: list[str],
        document_id: str | None = None,
        document_type: str | None = None,
        expand_parent: bool = True,
    ) -> list[RetrievalResult]:
        by_chunk: dict[str, RetrievalResult] = {}
        for query in queries:
            for result in self.search(
                query,
                document_id=document_id,
                document_type=document_type,
                expand_parent=expand_parent,
            ):
                existing = by_chunk.get(result.chunk_id)
                if existing is None or result.score > existing.score:
                    by_chunk[result.chunk_id] = result
        merged = list(by_chunk.values())
        merged.sort(key=lambda x: x.score, reverse=True)
        return merged
