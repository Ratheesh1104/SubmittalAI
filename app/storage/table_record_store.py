"""SQLite-backed table cell record store."""

from __future__ import annotations

import json
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List

from models.table_record import TableCellRecord


class TableRecordStore(ABC):

    @abstractmethod
    def save_many(self, records: List[TableCellRecord]) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_by_document_pages(
        self, document_id: str, pages: List[int]
    ) -> List[TableCellRecord]:
        raise NotImplementedError


class SqliteTableRecordStore(TableRecordStore):

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS table_records (
                    document_id TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    source_table_id TEXT NOT NULL,
                    row_index INTEGER NOT NULL,
                    row_label TEXT NOT NULL,
                    col_header TEXT NOT NULL,
                    value TEXT NOT NULL,
                    unit TEXT,
                    raw_row_text TEXT NOT NULL,
                    bbox TEXT,
                    equipment_tag TEXT
                )
                """
            )
            existing_cols = {
                row[1]
                for row in conn.execute("PRAGMA table_info(table_records)").fetchall()
            }
            if "equipment_tag" not in existing_cols:
                conn.execute("ALTER TABLE table_records ADD COLUMN equipment_tag TEXT")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_table_records_doc_page "
                "ON table_records(document_id, page_number)"
            )

    def save_many(self, records: List[TableCellRecord]) -> None:
        if not records:
            return
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO table_records
                (document_id, page_number, source_table_id, row_index,
                 row_label, col_header, value, unit, raw_row_text, bbox,
                 equipment_tag)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r.document_id,
                        r.page_number,
                        r.source_table_id,
                        r.row_index,
                        r.row_label,
                        r.col_header,
                        r.value,
                        r.unit,
                        r.raw_row_text,
                        json.dumps(r.bbox) if r.bbox else None,
                        r.equipment_tag,
                    )
                    for r in records
                ],
            )

    def get_by_document_pages(
        self, document_id: str, pages: List[int]
    ) -> List[TableCellRecord]:
        if not pages:
            return []
        placeholders = ",".join("?" for _ in pages)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM table_records
                WHERE document_id = ? AND page_number IN ({placeholders})
                """,
                (document_id, *pages),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> TableCellRecord:
        bbox = json.loads(row["bbox"]) if row["bbox"] else None
        return TableCellRecord(
            document_id=row["document_id"],
            page_number=row["page_number"],
            source_table_id=row["source_table_id"],
            row_index=row["row_index"],
            row_label=row["row_label"],
            col_header=row["col_header"],
            value=row["value"],
            unit=row["unit"],
            raw_row_text=row["raw_row_text"],
            bbox=tuple(bbox) if bbox else None,
            equipment_tag=row["equipment_tag"],
        )
