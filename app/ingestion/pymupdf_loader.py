"""PyMuPDF page extraction."""

from __future__ import annotations

from typing import Dict, List

import fitz


class PyMuPDFLoader:

    def load_pages(self, pdf_path: str) -> List[Dict]:
        document = fitz.open(pdf_path)
        pages: List[Dict] = []
        try:
            for page_index in range(len(document)):
                page = document.load_page(page_index)
                text = page.get_text("text", sort=True)
                pages.append(
                    {
                        "page_number": page_index + 1,
                        "text": text.strip(),
                        "tables": self._extract_tables(page),
                    }
                )
        finally:
            document.close()
        return pages

    @staticmethod
    def _extract_tables(page: "fitz.Page") -> List[Dict]:
        # Positioned text blocks let us find the heading line immediately
        # above each table (e.g. "RTU-1 Performance Data") — the common
        # real-world pattern for multi-equipment submittals that print one
        # table per unit rather than one wide table with a column per unit.
        blocks = page.get_text("blocks")
        tables: List[Dict] = []
        for table_index, table in enumerate(page.find_tables().tables):
            bbox = tuple(table.bbox) if table.bbox else None
            tables.append(
                {
                    "table_id": f"p{page.number + 1}_t{table_index}",
                    "bbox": bbox,
                    "rows": table.extract(),
                    "heading": _nearest_heading_above(blocks, bbox) if bbox else None,
                }
            )
        return tables


def _nearest_heading_above(blocks: list, table_bbox: tuple) -> str | None:
    """Text of the closest block sitting just above the table (within one
    line's worth of gap), or None if nothing qualifies."""
    table_top = table_bbox[1]
    best_text: str | None = None
    best_gap: float | None = None
    for block in blocks:
        x0, y0, x1, y1, text = block[0], block[1], block[2], block[3], block[4]
        text = text.strip()
        if not text:
            continue
        gap = table_top - y1
        if gap < 0 or gap > 40:
            continue
        if best_gap is None or gap < best_gap:
            best_gap = gap
            best_text = text
    return best_text
