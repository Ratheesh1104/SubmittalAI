"""Child chunk model — searchable units linked to a parent."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ChildChunk:
    child_id: str
    parent_id: str
    document_id: str
    document_type: str
    page_number: int
    chunk_index: int
    text: str
