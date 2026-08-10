"""Split parent documents into child chunks for indexing."""

from __future__ import annotations

import re
from typing import List

from indexing.chunker import SemanticChunker
from models.child_chunk import ChildChunk
from models.parent_document import ParentDocument

_PAGE_MARK_RE = re.compile(r"---PAGE:(\d+)---\s*", re.MULTILINE)


def _pages_from_parent(parent: ParentDocument) -> list[dict]:
    """Split parent content into per-page texts with real PDF page numbers."""
    if "---PAGE:" not in parent.content:
        return [{"page_number": parent.page_start, "text": parent.content}]

    pages: list[dict] = []
    parts = _PAGE_MARK_RE.split(parent.content)
    if len(parts) < 3:
        return [{"page_number": parent.page_start, "text": parent.content}]

    for idx in range(1, len(parts), 2):
        page_number = int(parts[idx])
        text = parts[idx + 1].strip()
        if text:
            pages.append({"page_number": page_number, "text": text})

    if not pages:
        return [{"page_number": parent.page_start, "text": parent.content}]
    return pages


class ChildBuilder:

    def __init__(self, chunk_size: int = 500, overlap: int = 100) -> None:
        self._chunker = SemanticChunker(chunk_size=chunk_size, overlap=overlap)

    def build(self, parent: ParentDocument) -> List[ChildChunk]:
        pages = _pages_from_parent(parent)
        raw_chunks = self._chunker.chunk_text(
            pages,
            document_type=parent.document_type,
            document_id=parent.document_id,
            parent_id=parent.parent_id,
        )
        children: List[ChildChunk] = []
        for chunk in raw_chunks:
            children.append(
                ChildChunk(
                    child_id=chunk["chunk_id"],
                    parent_id=parent.parent_id,
                    document_id=parent.document_id,
                    document_type=parent.document_type,
                    page_number=chunk["page_number"],
                    chunk_index=chunk["chunk_index"],
                    text=chunk["text"],
                )
            )
        return children
