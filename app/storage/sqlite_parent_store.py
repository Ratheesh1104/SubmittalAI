"""SQLite-backed parent document store."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import List

from models.parent_document import ParentDocument
from storage.interfaces import ParentStore


class SQLiteParentStore(ParentStore):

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
                CREATE TABLE IF NOT EXISTS parents (
                    parent_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    document_type TEXT NOT NULL,
                    section_number TEXT NOT NULL,
                    page_start INTEGER NOT NULL,
                    page_end INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_parents_doc ON parents(document_id)"
            )

    def save(self, parent: ParentDocument) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO parents
                (parent_id, document_id, document_type, section_number,
                 page_start, page_end, content, content_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    parent.parent_id,
                    parent.document_id,
                    parent.document_type,
                    parent.section_number,
                    parent.page_start,
                    parent.page_end,
                    parent.content,
                    parent.content_hash,
                ),
            )

    def get(self, parent_id: str) -> ParentDocument | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM parents WHERE parent_id = ?",
                (parent_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_parent(row)

    def list_by_document(self, document_id: str) -> List[ParentDocument]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM parents WHERE document_id = ? ORDER BY page_start",
                (document_id,),
            ).fetchall()
        return [self._row_to_parent(row) for row in rows]

    @staticmethod
    def _row_to_parent(row: sqlite3.Row) -> ParentDocument:
        return ParentDocument(
            parent_id=row["parent_id"],
            document_id=row["document_id"],
            document_type=row["document_type"],
            section_number=row["section_number"],
            page_start=row["page_start"],
            page_end=row["page_end"],
            content=row["content"],
            content_hash=row["content_hash"],
        )
