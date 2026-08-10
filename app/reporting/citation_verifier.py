"""Re-open the cited PDF page and confirm the quote is actually there."""

from __future__ import annotations

import re
from pathlib import Path

import fitz

from utils.text_normalize import normalize_for_match


def verify_citation(pdf_path: Path, page_number: int, quote: str) -> bool:
    """True if `quote` (or a distinctive snippet of it) appears on the cited page.

    Guards against a shipped PASS/FAIL whose citation was hallucinated or
    mis-cited — the row must be downgraded to NEEDS_INFO rather than shown to
    a reviewer as confidently wrong.
    """
    quote = quote.strip()
    if not quote or page_number <= 0:
        return False

    document = fitz.open(pdf_path)
    try:
        if not (1 <= page_number <= len(document)):
            return False
        page_text = document.load_page(page_number - 1).get_text("text")
    finally:
        document.close()

    norm_page = normalize_for_match(page_text)

    # Structured (table-derived) evidence joins "label: value" for
    # readability, but a table's label and its value are not necessarily
    # textually adjacent once a page is flattened to reading-order text (a
    # wide table's header and its data row can be separated by every other
    # column's value) — verify each colon-separated part independently
    # rather than requiring one contiguous span.
    parts = [p for p in (part.strip() for part in quote.split(":")) if p]
    if len(parts) > 1:
        return all(_snippet_on_page(part, norm_page) for part in parts)

    return _snippet_on_page(quote, norm_page)


def _snippet_on_page(text: str, norm_page: str) -> bool:
    norm = normalize_for_match(text)
    if not norm:
        return False
    if len(norm) < 4:
        # A short/numeric-only part (e.g. a bare value like "90") needs a
        # word-boundary match — a plain substring check would also match
        # inside an unrelated larger number like "1900".
        return bool(re.search(rf"\b{re.escape(norm)}\b", norm_page))
    if norm in norm_page:
        return True
    snippet = norm[: min(50, len(norm))]
    return len(snippet) >= 12 and snippet in norm_page
