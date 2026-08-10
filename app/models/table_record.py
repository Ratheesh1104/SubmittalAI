"""Structured cell record extracted from a table at ingestion time."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TableCellRecord:
    document_id: str
    page_number: int
    source_table_id: str
    row_index: int
    row_label: str
    col_header: str
    value: str
    unit: str | None
    raw_row_text: str
    bbox: tuple[float, float, float, float] | None = None
    equipment_tag: str | None = None
