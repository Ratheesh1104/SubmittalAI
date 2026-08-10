"""Base retriever interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from models.retrieval_models import SearchCandidate


class BaseRetriever(ABC):

    @abstractmethod
    def build_index(self, chunks: List[dict]) -> None:
        raise NotImplementedError

    @abstractmethod
    def search(
        self,
        query: str,
        top_k: int = 10,
        document_id: str | None = None,
        document_type: str | None = None,
    ) -> List[SearchCandidate]:
        raise NotImplementedError
