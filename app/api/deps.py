"""Application wiring — shared dependencies for API and CLI."""

from __future__ import annotations

from dataclasses import dataclass

from pathlib import Path

from config import CHROMA_PATH, EMBEDDING_MODEL, SQLITE_PATH
from embeddings.embedder import Embedder
from ingestion.pipeline import IngestionPipeline
from llm.client import LLMClient
from llm.compliance_checker import ComplianceChecker
from llm.config import LLMConfig, load_llm_config
from llm.factory import build_llm_client
from llm.requirement_extractor import RequirementExtractor
from reporting.report_builder import ReportBuilder
from retrieval.bm25_retriever import BM25Retriever
from retrieval.config import ComplianceConfig, RetrievalConfig
from retrieval.engine import RetrievalEngine
from retrieval.hybrid_retriever import HybridRetriever
from retrieval.parent_retriever import ParentRetriever
from retrieval.reranker import BGECrossEncoder
from retrieval.review_orchestrator import ReviewOrchestrator
from retrieval.vector_retriever import VectorRetriever
from storage.document_file_store import DocumentFileStore
from storage.report_store import ReportStore
from storage.sqlite_parent_store import SQLiteParentStore
from storage.table_record_store import SqliteTableRecordStore
from vectordb.chroma_indexer import ChromaIndexer


@dataclass
class AppContext:
    ingestion: IngestionPipeline
    review_orchestrator: ReviewOrchestrator
    report_builder: ReportBuilder
    report_store: ReportStore


def build_app_context(
    llm: LLMClient | None = None,
    llm_config: LLMConfig | None = None,
    *,
    sqlite_path: Path | None = None,
    chroma_path: Path | None = None,
) -> AppContext:
    from pathlib import Path as _Path

    llm_config = llm_config or load_llm_config()
    llm = llm or build_llm_client(llm_config)
    compliance_config = ComplianceConfig.from_llm(llm_config)
    retrieval_config = RetrievalConfig()

    db_path = sqlite_path or SQLITE_PATH
    chroma_db_path = chroma_path or CHROMA_PATH
    db_path = _Path(db_path)
    chroma_db_path = _Path(chroma_db_path)

    parent_store = SQLiteParentStore(db_path)
    chroma = ChromaIndexer(chroma_db_path)
    bm25 = BM25Retriever()
    embedder = Embedder(EMBEDDING_MODEL)
    table_record_store = SqliteTableRecordStore(db_path)
    document_file_store = DocumentFileStore(db_path.parent / "documents")

    ingestion = IngestionPipeline(
        parent_store,
        chroma,
        bm25,
        embedder,
        table_record_store=table_record_store,
        document_file_store=document_file_store,
    )

    vector = VectorRetriever(chroma, embedder)
    hybrid = HybridRetriever(
        bm25=bm25,
        vector=vector,
        bm25_weight=retrieval_config.bm25_weight,
        vector_weight=retrieval_config.vector_weight,
    )
    reranker = BGECrossEncoder(model_name=retrieval_config.reranker_model)
    parent_retriever = ParentRetriever(parent_store)
    retrieval_engine = RetrievalEngine(
        hybrid_retriever=hybrid,
        chroma=chroma,
        reranker=reranker,
        parent_retriever=parent_retriever,
        config=retrieval_config,
    )

    requirement_extractor = RequirementExtractor(llm, compliance_config, db_path)
    compliance_checker = ComplianceChecker(
        llm, compliance_config, table_record_store=table_record_store
    )
    report_store = ReportStore(db_path)
    review_orchestrator = ReviewOrchestrator(
        parent_store=parent_store,
        requirement_extractor=requirement_extractor,
        compliance_checker=compliance_checker,
        retrieval_engine=retrieval_engine,
        report_store=report_store,
        document_file_store=document_file_store,
    )

    return AppContext(
        ingestion=ingestion,
        review_orchestrator=review_orchestrator,
        report_builder=ReportBuilder(),
        report_store=report_store,
    )
