"""Merge PyMuPDF and optional Docling page data."""

from __future__ import annotations

from typing import Dict, List


class DocumentMerger:

    def merge(
        self,
        pymupdf_pages: List[Dict],
        docling_pages: List[Dict] | None = None,
    ) -> List[Dict]:
        docling_lookup: Dict[int, Dict] = {}
        if docling_pages:
            for page in docling_pages:
                docling_lookup[page["page_number"]] = page

        merged: List[Dict] = []
        for page in pymupdf_pages:
            page_no = page["page_number"]
            docling = docling_lookup.get(page_no, {})
            merged.append(
                {
                    "page_number": page_no,
                    "text": page["text"],
                    "tables": docling.get("tables") or page.get("tables", []),
                    "figures": docling.get("figures", []),
                    "layout": docling.get("layout", {}),
                }
            )
        return merged
