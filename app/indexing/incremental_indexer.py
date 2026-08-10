"""Incremental indexer — skip unchanged parents via content hash."""

from __future__ import annotations

from typing import List

from embeddings.embedder import Embedder
from ingestion.child_builder import ChildBuilder
from models.child_chunk import ChildChunk
from models.parent_document import ParentDocument
from storage.interfaces import ChildIndexer, ParentStore


class IncrementalIndexer:

    def __init__(
        self,
        parent_store: ParentStore,
        child_indexer: ChildIndexer,
        embedder: Embedder,
        child_builder: ChildBuilder | None = None,
    ) -> None:
        self._parent_store = parent_store
        self._child_indexer = child_indexer
        self._embedder = embedder
        self._child_builder = child_builder or ChildBuilder()

    def index_parents(self, parents: List[ParentDocument]) -> List[ChildChunk]:
        all_children: List[ChildChunk] = []
        to_index: List[ChildChunk] = []

        for parent in parents:
            existing = self._find_existing(parent)
            if existing and existing.content_hash == parent.content_hash:
                children = self._child_builder.build(parent)
                all_children.extend(children)
                continue

            self._parent_store.save(parent)
            children = self._child_builder.build(parent)
            all_children.extend(children)
            to_index.extend(children)

        if to_index:
            embeddings = self._embedder.encode([c.text for c in to_index])
            self._child_indexer.index(to_index, embeddings)

        return all_children

    def _find_existing(self, parent: ParentDocument) -> ParentDocument | None:
        for stored in self._parent_store.list_by_document(parent.document_id):
            if stored.section_number == parent.section_number:
                return stored
        return None
