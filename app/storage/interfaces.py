"""Storage interfaces for parent documents and child indexing."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Protocol

from models.child_chunk import ChildChunk
from models.parent_document import ParentDocument


class ParentStore(ABC):

    @abstractmethod
    def save(self, parent: ParentDocument) -> None:
        raise NotImplementedError

    @abstractmethod
    def get(self, parent_id: str) -> ParentDocument | None:
        raise NotImplementedError

    @abstractmethod
    def list_by_document(self, document_id: str) -> List[ParentDocument]:
        raise NotImplementedError


class ChildIndexer(Protocol):

    def index(self, children: List[ChildChunk], embeddings) -> None:
        ...

    def delete_by_document(self, document_id: str) -> None:
        ...
