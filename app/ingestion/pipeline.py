"""End-to-end document ingestion pipeline."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import List, Literal

from config import CHUNK_OVERLAP, CHUNK_SIZE, EMBEDDING_MODEL
from embeddings.embedder import Embedder
from ingestion.child_builder import ChildBuilder
from ingestion.document_merger import DocumentMerger
from ingestion.parent_builder import ParentBuilder
from ingestion.pymupdf_loader import PyMuPDFLoader
from ingestion.table_records import build_table_records
from indexing.incremental_indexer import IncrementalIndexer
from models.child_chunk import ChildChunk
from retrieval.bm25_retriever import BM25Retriever
from storage.document_file_store import DocumentFileStore
from storage.interfaces import ParentStore
from storage.table_record_store import TableRecordStore
from vectordb.chroma_indexer import ChromaIndexer

DocumentType = Literal["SPEC", "SUBMITTAL"]


class IngestionPipeline:

    def __init__(
        self,
        parent_store: ParentStore,
        chroma: ChromaIndexer,
        bm25: BM25Retriever,
        embedder: Embedder | None = None,
        table_record_store: TableRecordStore | None = None,
        document_file_store: DocumentFileStore | None = None,
    ) -> None:
        self._parent_store = parent_store
        self._chroma = chroma
        self._bm25 = bm25
        self._embedder = embedder or Embedder(EMBEDDING_MODEL)
        self._child_builder = ChildBuilder(CHUNK_SIZE, CHUNK_OVERLAP)
        self._indexer = IncrementalIndexer(
            parent_store=parent_store,
            child_indexer=chroma,
            embedder=self._embedder,
            child_builder=self._child_builder,
        )
        self._table_record_store = table_record_store
        self._document_file_store = document_file_store
        self._all_chunks: List[dict] = []

    def ingest(self, pdf_path: Path, document_type: DocumentType) -> str:
        document_id = str(uuid.uuid4())
        if self._document_file_store is not None:
            self._document_file_store.save(document_id, pdf_path)

        pages = self._load_pages(pdf_path)
        if self._table_record_store is not None:
            table_records = build_table_records(document_id, pages)
            self._table_record_store.save_many(table_records)

        parents = ParentBuilder().build(pages, document_id, document_type)
        children = self._indexer.index_parents(parents)

        chunk_dicts = [self._child_to_dict(c) for c in children]
        self._all_chunks.extend(chunk_dicts)
        self._bm25.build_index(self._all_chunks)
        return document_id

    @staticmethod
    def _child_to_dict(child: ChildChunk) -> dict:
        return {
            "chunk_id": child.child_id,
            "parent_id": child.parent_id,
            "document_id": child.document_id,
            "document_type": child.document_type,
            "page_number": child.page_number,
            "chunk_index": child.chunk_index,
            "text": child.text,
        }

    def _load_pages(self, pdf_path: Path) -> list[dict]:
        loader = PyMuPDFLoader()
        merger = DocumentMerger()
        pymupdf_pages = loader.load_pages(str(pdf_path))
        return merger.merge(pymupdf_pages, docling_pages=None)
