"""Persists uploaded source PDFs so cited pages can be re-opened later."""

from __future__ import annotations

import shutil
from pathlib import Path


class DocumentFileStore:

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, document_id: str, src_path: Path) -> Path:
        dest = self._path_for(document_id)
        shutil.copyfile(src_path, dest)
        return dest

    def get_path(self, document_id: str) -> Path | None:
        dest = self._path_for(document_id)
        return dest if dest.exists() else None

    def _path_for(self, document_id: str) -> Path:
        return self._base_dir / f"{document_id}.pdf"
