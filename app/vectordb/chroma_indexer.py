"""ChromaDB child chunk indexer."""

from __future__ import annotations

from typing import List

import chromadb

from models.child_chunk import ChildChunk


class ChromaIndexer:

    COLLECTION_NAME = "submittal_review"

    def __init__(self, db_path) -> None:
        self.client = chromadb.PersistentClient(path=str(db_path))
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME
        )

    def index(self, children: List[ChildChunk], embeddings) -> None:
        if not children:
            return
        self.collection.add(
            ids=[c.child_id for c in children],
            documents=[c.text for c in children],
            embeddings=embeddings.tolist(),
            metadatas=[
                {
                    "parent_id": c.parent_id,
                    "document_id": c.document_id,
                    "document_type": c.document_type,
                    "page_number": c.page_number,
                    "chunk_index": c.chunk_index,
                }
                for c in children
            ],
        )

    def delete_by_document(self, document_id: str) -> None:
        try:
            self.collection.delete(where={"document_id": document_id})
        except Exception:
            pass

    def query(self, embedding, top_k: int = 10, where: dict | None = None) -> dict:
        kwargs: dict = {
            "query_embeddings": [embedding],
            "n_results": top_k,
        }
        if where:
            kwargs["where"] = where
        return self.collection.query(**kwargs)

    def get_chunk_by_index(
        self,
        document_id: str,
        chunk_index: int,
    ) -> dict | None:
        result = self.collection.get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"chunk_index": chunk_index},
                ]
            }
        )
        if not result["documents"]:
            return None
        return {
            "text": result["documents"][0],
            "metadata": result["metadatas"][0],
        }

    def get_neighbor_chunks(
        self,
        document_id: str,
        chunk_index: int,
        window: int = 1,
    ) -> list:
        chunks = []
        for idx in range(chunk_index - window, chunk_index + window + 1):
            if idx < 0:
                continue
            hit = self.get_chunk_by_index(document_id, idx)
            if hit:
                chunks.append(hit)
        return chunks
