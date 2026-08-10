"""Build structured cell records from detected page tables."""

from __future__ import annotations

import re

from llm.value_unit import split_value_unit
from models.table_record import TableCellRecord

# Equipment tags in mechanical/electrical submittals follow a short,
# consistent shape across trades and manufacturers: a 1-6 letter prefix, a
# hyphen, digits, optional trailing letter — RTU-1, AHU-2A, CH-1, CU-3,
# FCU-12, VAV-101, EF-1, P-2, B-1, XFMR-1. Deliberately not a hardcoded
# vocabulary of known prefixes (HVAC-only) since submittals cover any
# equipment type; the hyphen + digit-run structure is what's actually
# distinctive, not the letters.
_UNIT_TAG_RE = re.compile(r"\b([A-Za-z]{1,6}-\d{1,4}[A-Za-z]?)\b")


def _find_unit_tag(text: str) -> str | None:
    match = _UNIT_TAG_RE.search(text)
    return match.group(1).upper() if match else None


def _clean_cell(cell: object) -> str:
    if cell is None:
        return ""
    return re.sub(r"\s+", " ", str(cell)).strip()


def build_table_records(document_id: str, pages: list[dict]) -> list[TableCellRecord]:
    """Pair each table's header row with each data row positionally.

    Row/column association is mechanical (by grid position), not reconstructed
    from flattened text, so it cannot suffer the row/column-swap failure mode
    that regex-on-flattened-text extraction is prone to.
    """
    records: list[TableCellRecord] = []

    for page in pages:
        page_number = page.get("page_number", 0)
        tables = page.get("tables") or []

        for table_idx, table in enumerate(tables):
            rows = table.get("rows") or []
            if len(rows) < 2:
                continue

            table_id = table.get("table_id") or f"p{page_number}_t{table_idx}"
            bbox = table.get("bbox")
            bbox_tuple = tuple(bbox) if bbox else None
            header = [_clean_cell(c) for c in rows[0]]
            # Table-per-unit pattern: a heading like "RTU-1 Performance
            # Data" sitting just above this table. Column-per-unit pattern
            # (below, per-cell) takes precedence when both are present.
            heading_tag = _find_unit_tag(table.get("heading") or "")

            for row_index, row in enumerate(rows[1:], start=1):
                if not row:
                    continue
                row_label = _clean_cell(row[0])
                if not row_label:
                    continue
                raw_row_text = " | ".join(_clean_cell(c) for c in row)
                row_label_tag = _find_unit_tag(row_label)

                for col_index in range(1, len(row)):
                    cell_text = _clean_cell(row[col_index])
                    if not cell_text:
                        continue
                    col_header = (
                        header[col_index]
                        if col_index < len(header) and header[col_index]
                        else f"col{col_index}"
                    )
                    _, unit = split_value_unit(cell_text)
                    equipment_tag = (
                        _find_unit_tag(col_header) or row_label_tag or heading_tag
                    )
                    records.append(
                        TableCellRecord(
                            document_id=document_id,
                            page_number=page_number,
                            source_table_id=table_id,
                            row_index=row_index,
                            row_label=row_label,
                            col_header=col_header,
                            value=cell_text,
                            unit=unit or None,
                            raw_row_text=raw_row_text,
                            bbox=bbox_tuple,
                            equipment_tag=equipment_tag,
                        )
                    )

    return records
