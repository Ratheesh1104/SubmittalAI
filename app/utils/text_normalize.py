"""Shared text normalization for grounding/citation substring checks."""

from __future__ import annotations

import re


def normalize_for_match(text: str) -> str:
    """Lowercase, collapse whitespace, and drop light connector punctuation.

    Layout-driven PDF text extraction often puts a label and its value on
    separate lines with no literal separator, while our own evidence-text
    formatting may join them with ":" for readability — treat those
    connectors as whitespace so the two still compare equal.
    """
    text = re.sub(r"[:|]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()
