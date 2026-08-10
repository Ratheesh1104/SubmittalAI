"""Parse labeled numeric fields from submittal text (label: value unit)."""

from __future__ import annotations

import re

from llm.unit_coherence import units_compatible
from models.requirement_item import RequirementItem

_LABEL_VALUE_RE = re.compile(
    r"^(.{3,70}?)\s*[:]\s*(\d+(?:\.\d+)?)\s*([A-Za-z°/.%-]{0,20})?\s*$",
    re.IGNORECASE,
)

_TABLE_CELL_RE = re.compile(
    r"([A-Za-z][A-Za-z\s/()%-]{2,50})\s+(\d+(?:\.\d+)?)\s*([A-Za-z°/.%-]{0,12})?",
    re.IGNORECASE,
)


def parse_labeled_fields(context: str) -> list[dict]:
    """Extract (label, value, unit, line) tuples from colon- or table-style rows."""
    fields: list[dict] = []
    seen: set[tuple[str, float]] = set()

    for line in context.splitlines():
        line = line.strip()
        if not line or line.startswith("--- Page"):
            continue

        matches = list(_LABEL_VALUE_RE.finditer(line))
        if not matches:
            if line.count("  ") >= 2 or "\t" in line:
                matches = list(_TABLE_CELL_RE.finditer(line))

        for match in matches:
            label = match.group(1).strip().lower()
            value = float(match.group(2))
            unit = (match.group(3) or "").strip().lower()
            key = (label, value)
            if key in seen:
                continue
            seen.add(key)
            fields.append(
                {
                    "label": label,
                    "value": value,
                    "unit": unit,
                    "line": line,
                }
            )
    return fields


def _requirement_label_hints(requirement: RequirementItem) -> tuple[str, ...]:
    text = requirement.requirement_text.lower()
    tokens = re.findall(r"[a-z]{4,}", text)
    extra: list[str] = []
    if "iplv" in text:
        extra.append("iplv")
    if "full-load" in text or "full load" in text:
        extra.extend(("full-load", "full load", "full load efficiency"))
    if "leaving" in text and "water" in text:
        extra.extend(("leaving water", "lwt", "evaporator leaving"))
    if "entering" in text and "water" in text:
        extra.extend(("entering water", "ewt", "condenser entering"))
    if "capacity" in text or (requirement.unit or "").lower() in ("tons", "ton"):
        extra.extend(("capacity", "nominal", "cooling"))
    if "refrigerant" in text:
        extra.append("refrigerant")
    if "warranty" in text:
        extra.extend(("warranty", "warranted"))
    if "compressor" in text:
        extra.append("compressor")
    merged = list(dict.fromkeys(tokens + extra))
    return tuple(merged)


def _label_score(label: str, hints: tuple[str, ...], requirement: RequirementItem) -> float:
    score = 0.0
    req_lower = requirement.requirement_text.lower()

    for hint in hints:
        if hint in label:
            score += 2.0

    if "iplv" in req_lower:
        if "iplv" in label:
            score += 5.0
        if "full" in label and "iplv" not in label:
            score -= 6.0

    if ("full-load" in req_lower or "full load" in req_lower) and "iplv" not in req_lower:
        if "full" in label or "full-load" in label:
            score += 3.0
        if "iplv" in label:
            score -= 6.0

    if "test condition" in label or "test cond" in label:
        score -= 8.0

    if "warranty" in req_lower:
        if "warranty" in label or "warranted" in label:
            score += 4.0
        if any(bad in label for bad in ("ampacity", "mca", "mocp", "circuit", "voltage")):
            score -= 10.0

    if "compressor" in req_lower:
        if "compressor" in label:
            score += 4.0

    if "leaving" in req_lower and "leaving" not in label and "lwt" not in label:
        score -= 2.0
    if "entering" in req_lower and "entering" not in label and "ewt" not in label:
        score -= 2.0

    # A label sharing one word with the requirement isn't the same field —
    # "Refrigerant Relief Vent" vs a "Refrigerant" requirement share
    # "refrigerant" but "relief"/"vent" mean it's a different, more specific
    # field. Penalize label words the requirement doesn't account for
    # (excluding generic table-schema words like "Description"/"Material").
    label_tokens = set(re.findall(r"[a-z]{4,}", label)) - _GENERIC_LABEL_WORDS
    req_tokens = set(re.findall(r"[a-z]{4,}", req_lower))
    unexplained = sum(
        1 for tok in label_tokens if not any(_stems_match(tok, rt) for rt in req_tokens)
    )
    score -= unexplained

    return score


_GENERIC_LABEL_WORDS = frozenset({
    "description", "value", "data", "type", "material", "rating",
    "info", "information", "details", "field", "spec", "column", "overall",
})


def _stems_match(a: str, b: str) -> bool:
    n = min(len(a), len(b), 4)
    return a[:n] == b[:n]


def match_labeled_field(
    requirement: RequirementItem,
    context: str,
    expected: float,
) -> dict | None:
    """Match requirement to best labeled field in context."""
    fields = parse_labeled_fields(context)
    if not fields:
        return None

    hints = _requirement_label_hints(requirement)
    unit = (requirement.unit or "").lower().replace(" ", "")
    candidates: list[dict] = []

    for field in fields:
        label = field["label"]
        score = _label_score(label, hints, requirement)
        if score < 2.0:
            continue

        field_unit = field["unit"].replace(" ", "")
        line = field["line"]
        if not units_compatible(requirement.unit, field_unit or None, line):
            continue

        candidates.append(
            {
                **field,
                "score": score,
                "delta": abs(field["value"] - expected),
            }
        )

    if not candidates:
        return None

    candidates.sort(key=lambda c: (-c["score"], c["delta"]))
    best = candidates[0]
    return best
