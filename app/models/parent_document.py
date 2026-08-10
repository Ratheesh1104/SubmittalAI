"""Parent document model — larger spec/submittal sections."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ParentDocument:
    parent_id: str
    document_id: str
    document_type: str
    section_number: str
    page_start: int
    page_end: int
    content: str
    content_hash: str
