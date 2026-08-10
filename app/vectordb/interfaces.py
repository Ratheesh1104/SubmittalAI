"""Vector database interface protocol."""

from __future__ import annotations

from typing import Protocol


class VectorStore(Protocol):

    def query(self, embedding, top_k: int = 10, where: dict | None = None) -> dict:
        ...

    def get_neighbor_chunks(
        self,
        document_id: str,
        chunk_index: int,
        window: int = 1,
    ) -> list:
        ...
