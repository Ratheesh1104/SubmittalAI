"""Match requirements against structured table-cell records (not flattened text)."""

from __future__ import annotations

import re

from llm.field_extractor import _label_score, _requirement_label_hints
from llm.unit_coherence import units_compatible
from llm.value_unit import split_value_unit
from models.requirement_item import RequirementItem
from models.table_record import TableCellRecord

_NUMERIC_HEADER_RE = re.compile(r"^\d+(\.\d+)?$")
_DISAGGREGATION_CUES = ("octave", "by band", "per band")


def find_structured_evidence(
    requirement: RequirementItem,
    records: list[TableCellRecord],
    expected: float | None,
) -> dict | None:
    """Return the best table-cell match for a requirement, or None.

    Row/column association comes from the source table's own grid geometry
    (captured at ingestion), not from regex reassembly of flattened text — so a
    match here cannot suffer the row/column-swap failure mode that flattened
    extraction is prone to.
    """
    if not records:
        return None

    hints = _requirement_label_hints(requirement)
    wants_disaggregated = any(
        cue in requirement.requirement_text.lower() for cue in _DISAGGREGATION_CUES
    )
    candidates: list[dict] = []

    for record in records:
        combined_label = f"{record.row_label} {record.col_header}".strip().lower()
        base_score = _label_score(combined_label, hints, requirement)
        if base_score < 2.0:
            continue

        # Below adjustments only re-rank among records that already passed
        # the hint-relevance bar above — they must never be able to admit an
        # otherwise-irrelevant record on their own (a generic "+overall"
        # bonus could otherwise outscore a genuinely relevant field from a
        # completely different requirement).
        score = base_score

        # A bare-numeric column header (e.g. an octave-band frequency like
        # "1000" Hz) is not a real field label — it's a measurement axis, not
        # a summary value. Without this, tie-breaking by "closest numeric
        # value to the spec's expected value" can pick a per-band reading
        # instead of an explicit summary column (e.g. "Overall dBA").
        if _NUMERIC_HEADER_RE.match(record.col_header.strip()):
            score -= 8.0
        if "overall" in record.col_header.lower():
            if wants_disaggregated:
                # An aggregate/summary column can't answer a requirement
                # that asks for a disaggregated breakdown (e.g. "by octave
                # band") — don't force a confident match onto it.
                continue
            score += 3.0

        if score < 2.0:
            continue

        evidence = (
            record.value
            if record.row_label.lower() in record.value.lower()
            else f"{record.row_label}: {record.value}"
        )

        if expected is None:
            # Presence-only check (material/boolean/procedural — no numeric
            # threshold to compare against). The record's own row/column
            # label already grounds it structurally; a non-numeric value
            # ("AHRI Certified: Yes", "Compressor Type: Scroll") is a fully
            # valid match and must not be discarded just because it has no
            # number to parse.
            candidates.append(
                {
                    "value": record.value,
                    "evidence": evidence,
                    "score": score + 8.0,
                    "page": record.page_number,
                    "delta": 0.0,
                }
            )
            continue

        value, parsed_unit = split_value_unit(record.value)
        if value is None:
            continue

        unit = record.unit or parsed_unit
        if not units_compatible(requirement.unit, unit, record.raw_row_text):
            continue

        candidates.append(
            {
                "value": value,
                "evidence": evidence,
                "score": score + 8.0,
                "page": record.page_number,
                "delta": abs(value - expected),
            }
        )

    if not candidates:
        return None

    candidates.sort(key=lambda c: (-c["score"], c["delta"]))
    return candidates[0]
