"""Project-wide paths and model constants."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
# ponytail: env overrides exist so Docker can point state at a mounted
# volume separate from the app code; unset in normal/local use, so behavior
# there is unchanged.
DATA_DIR = Path(os.environ.get("SUBMITTAL_DATA_DIR", BASE_DIR / "data"))
CHROMA_PATH = Path(os.environ.get("SUBMITTAL_CHROMA_PATH", BASE_DIR / "chroma_db"))
SQLITE_PATH = Path(os.environ.get("SUBMITTAL_SQLITE_PATH", BASE_DIR / "submittal_review.db"))

EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"
RERANKER_MODEL = "BAAI/bge-reranker-base"

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
