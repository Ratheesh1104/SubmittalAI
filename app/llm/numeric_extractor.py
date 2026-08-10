"""Field-aware numeric extraction from page-tagged submittal context."""

from __future__ import annotations

import re

from llm.field_extractor import match_labeled_field
from llm.structured_field_matcher import find_structured_evidence
from llm.unit_coherence import units_compatible, value_appears_with_unit
from models.requirement_item import RequirementItem
from models.table_record import TableCellRecord
from retrieval.page_context import page_at_position

_FIELD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "capacity": ("capacity", "ton", "tons", "cooling", "nominal"),
    "efficiency": ("efficiency", "kw/ton", "kw per ton", "full-load", "full load", "iplv"),
    "sound": ("sound", "dba", "db", "noise", "octave"),
    "warranty": ("warranty", "warranted", "years", "year"),
    "refrigerant": ("refrigerant", "charge", "r-", "hfc"),
    "temperature": (
        "temperature", "temp", "°f", "deg f", "leaving water",
        "entering water", "evaporator", "condenser", "ewt", "lwt",
    ),
    "voltage": ("voltage", "volt", "phase", "frequency", "hz"),
    "merv": ("merv", "filtration", "filter"),
    "seer": ("seer", "seer2"),
    "clearance": ("clearance", "service", "tube pull", "maintenance"),
}

_SANITY: dict[str, tuple[float, float]] = {
    "tons": (50.0, 2500.0),
    "ton": (50.0, 2500.0),
    "years": (1.0, 30.0),
    "year": (1.0, 30.0),
    "dba": (40.0, 120.0),
    "db": (40.0, 120.0),
    "kw/ton": (0.25, 2.5),
    "merv": (1.0, 20.0),
    "seer": (10.0, 30.0),
    "seer2": (10.0, 30.0),
    "°f": (32.0, 120.0),
    "f": (32.0, 120.0),
    "degf": (32.0, 120.0),
    "deg": (32.0, 120.0),
    "lbs": (1.0, 5000.0),
    "lb": (1.0, 5000.0),
}

_NOISE_PATTERNS = (
    re.compile(r"\bSHEET\s+\d+\s+OF\s+\d+\b", re.IGNORECASE),
    re.compile(r"\bSECTION\s+\d+(?:\.\d+)*\b", re.IGNORECASE),
    re.compile(r"^\d{1,2}\s+\d{2}\s+\d{2}\b"),
)

_LOAD_PERCENT_PATTERNS = (
    re.compile(r"\b\d+\s*%\s*(?:load)?", re.IGNORECASE),
    re.compile(r"(?:%\s*load|load\s*%)", re.IGNORECASE),
    re.compile(r"\b(?:100|75|50|25)\s*%\s", re.IGNORECASE),
)

_TEST_CONDITION_RE = re.compile(
    r"test\s*condition|at\s*rated|ahri\s*\d+",
    re.IGNORECASE,
)

_CAPACITY_LABEL_RE = re.compile(
    r"\b(?:nominal|cooling|capacity|tonnage)\b", re.IGNORECASE
)

_STANDARD_REF_PATTERNS = (
    re.compile(r"\bAHRI\s*\d+\s*/\s*\d+\b", re.IGNORECASE),
    re.compile(r"\bASHRAE\s*(?:Standard\s*)?\d+", re.IGNORECASE),
    re.compile(r"\bISO\s*\d+", re.IGNORECASE),
    re.compile(r"\bANSI\s*/\s*\w+", re.IGNORECASE),
    re.compile(r"\b\d{3,4}\s*/\s*\d{3,4}\b"),
)


def _normalize_unit(unit: str | None) -> str:
    if not unit:
        return ""
    normalized = unit.strip().lower().replace(" ", "")
    if normalized in ("°f", "deg.f", "degreesf"):
        return "degf"
    return normalized


def _field_hints(requirement: RequirementItem) -> tuple[str, ...]:
    text = requirement.requirement_text.lower()
    hints: list[str] = []
    for keywords in _FIELD_KEYWORDS.values():
        if any(kw in text for kw in keywords):
            hints.extend(keywords)
    if requirement.unit:
        hints.append(_normalize_unit(requirement.unit))
    return tuple(dict.fromkeys(hints))


def _is_standard_reference_line(line: str) -> bool:
    return any(p.search(line) for p in _STANDARD_REF_PATTERNS)


def _is_load_percent_line(line: str) -> bool:
    return any(p.search(line) for p in _LOAD_PERCENT_PATTERNS)


def _is_test_condition_line(line: str) -> bool:
    return bool(_TEST_CONDITION_RE.search(line))


def _requires_capacity_label(requirement: RequirementItem, unit: str) -> bool:
    text = requirement.requirement_text.lower()
    return unit in ("tons", "ton") or any(
        k in text for k in ("capacity", "tonnage", "cooling", "nominal")
    )


def _is_noise_line(line: str) -> bool:
    if _is_test_condition_line(line):
        return True
    if _is_load_percent_line(line):
        return True
    if _is_standard_reference_line(line):
        return True
    return any(p.search(line) for p in _NOISE_PATTERNS)


def _in_sanity(value: float, unit: str) -> bool:
    bounds = _SANITY.get(unit.lower())
    if not bounds:
        return True
    return bounds[0] <= value <= bounds[1]


def _is_temperature_unit(unit: str) -> bool:
    return unit in ("°f", "f", "degf", "deg")


def _line_has_temp_context(line: str, hints: tuple[str, ...]) -> bool:
    lower = line.lower()
    if _is_test_condition_line(line):
        return False
    temp_terms = (
        "temp", "temperature", "°f", "deg f", "deg. f",
        "leaving", "entering", "evaporator", "condenser", "water", "lwt", "ewt",
    )
    return any(t in lower for t in temp_terms) or any(
        h in lower for h in hints if h in temp_terms
    )


def _req_wants_iplv(requirement: RequirementItem) -> bool:
    return "iplv" in requirement.requirement_text.lower()


def _req_wants_full_load(requirement: RequirementItem) -> bool:
    text = requirement.requirement_text.lower()
    return ("full-load" in text or "full load" in text) and "iplv" not in text


def _line_matches_efficiency_field(line: str, requirement: RequirementItem) -> bool:
    lower = line.lower()
    if _req_wants_iplv(requirement):
        return "iplv" in lower
    if _req_wants_full_load(requirement):
        return "full" in lower or "full-load" in lower or "full load" in lower
    return "efficiency" in lower or "kw/ton" in lower or "kw" in lower


def _requires_warranty_context(requirement: RequirementItem, unit: str) -> bool:
    text = requirement.requirement_text.lower()
    return unit in ("years", "year") or "warranty" in text


_YEAR_VALUE_PATTERNS = (
    re.compile(r"\((\d+(?:\.\d+)?)\)\s*years?\b", re.IGNORECASE),
    re.compile(r"\b(\d+(?:\.\d+)?)\s*years?\b", re.IGNORECASE),
)


def _extract_warranty_year_values(line: str) -> list[float]:
    values: list[float] = []
    seen: set[float] = set()
    for pattern in _YEAR_VALUE_PATTERNS:
        for match in pattern.finditer(line):
            val = float(match.group(1))
            if val not in seen:
                seen.add(val)
                values.append(val)
    return values


def _context_lines(context: str):
    """Yield individual non-empty lines from tagged context."""
    for line in context.splitlines():
        line = line.strip()
        if not line or line.startswith("--- Page"):
            continue
        yield line


def _paired_context_lines(context: str):
    """Yield consecutive line pairs for multi-line warranty prose."""
    raw = list(_context_lines(context))
    for idx, line in enumerate(raw):
        yield line
        if idx + 1 < len(raw):
            yield f"{line} {raw[idx + 1]}"


def _line_matches_warranty_field(line: str, requirement: RequirementItem) -> bool:
    lower = line.lower()
    if not any(w in lower for w in ("warranty", "warranted", "warranty statement")):
        return False
    if "compressor" in requirement.requirement_text.lower():
        return any(
            k in lower
            for k in (
                "compressor",
                "warranty statement",
                "parts and labor",
                "compressor warranty",
            )
        )
    return True


def _score_match(
    line: str,
    value: float,
    unit: str,
    hints: tuple[str, ...],
    expected: float,
    requirement: RequirementItem,
) -> float:
    lower = line.lower()
    if _is_noise_line(line):
        return -1.0
    if unit in ("kw/ton",) and not _line_matches_efficiency_field(line, requirement):
        return -1.0
    if _requires_warranty_context(requirement, unit) and not _line_matches_warranty_field(
        line, requirement
    ):
        return -1.0
    observed_unit = _extract_trailing_unit(line, value)
    if not units_compatible(unit or requirement.unit, observed_unit, line):
        return -1.0
    score = 0.0
    if unit and unit in lower:
        score += 3.0
    for hint in hints:
        if hint and hint in lower:
            score += 2.0
    if re.search(rf"{re.escape(str(value).rstrip('0').rstrip('.'))}", line):
        score += 1.0
    if _is_temperature_unit(unit):
        if not _line_has_temp_context(line, hints):
            score -= 4.0
        score -= abs(value - expected) * 0.05
    return score


def _extract_trailing_unit(line: str, value: float) -> str | None:
    value_pattern = re.escape(str(int(value)) if value == int(value) else str(value))
    match = re.search(
        rf"\b{value_pattern}\s*([A-Za-z°/.%-]{{1,12}})\b",
        line,
        re.IGNORECASE,
    )
    return match.group(1) if match else None


def extract_numeric_match(
    requirement: RequirementItem,
    context: str,
    table_records: list[TableCellRecord] | None = None,
) -> dict | None:
    """Return best field-aligned numeric match or None to defer to LLM.

    Table-derived records (from real table grid structure) are tried before
    flattened-text regex matching, since they carry mechanically-correct
    row/column association rather than reconstructed association.
    """
    if not requirement.expected_value or not requirement.comparison_operator:
        return None

    try:
        expected = float(requirement.expected_value)
    except ValueError:
        return None

    if table_records:
        structured = find_structured_evidence(requirement, table_records, expected)
        if structured and _in_sanity(
            structured["value"], _normalize_unit(requirement.unit) or ""
        ):
            return structured

    labeled = match_labeled_field(requirement, context, expected)
    if labeled:
        if not _in_sanity(labeled["value"], _normalize_unit(requirement.unit) or ""):
            labeled = None
        elif not value_appears_with_unit(
            labeled["value"], requirement.unit, labeled["line"]
        ):
            labeled = None
    if labeled:
        pos = context.find(labeled["line"])
        return {
            "value": labeled["value"],
            "evidence": labeled["line"],
            "score": labeled["score"] + 5.0,
            "page": page_at_position(context, max(pos, 0)),
            "delta": labeled["delta"],
        }

    unit = _normalize_unit(requirement.unit)
    hints = _field_hints(requirement)
    if not hints and unit:
        hints = (unit,)

    candidates: list[dict] = []

    if _requires_warranty_context(requirement, unit):
        for line in _paired_context_lines(context):
            if not _line_matches_warranty_field(line, requirement):
                continue
            for year_val in _extract_warranty_year_values(line):
                if not _in_sanity(year_val, "years"):
                    continue
                if not value_appears_with_unit(year_val, requirement.unit, line):
                    continue
                score = _score_match(line, year_val, unit, hints, expected, requirement)
                if score < 0:
                    score = 2.0
                if re.search(
                    rf"\b{int(year_val) if year_val == int(year_val) else year_val}\s*years?\s*standard",
                    line,
                    re.IGNORECASE,
                ):
                    score += 6.0
                if "(2)" in line or f"({int(year_val)})" in line:
                    score += 2.0
                pos = context.find(line[: min(40, len(line))])
                candidates.append(
                    {
                        "value": year_val,
                        "evidence": line[:400],
                        "score": score + 4.0,
                        "page": page_at_position(context, max(pos, 0)),
                        "delta": abs(year_val - expected),
                    }
                )

    unit_pattern = re.escape(unit) if unit else None

    for line in _context_lines(context):
        if _is_standard_reference_line(line):
            continue

        patterns: list[str] = []
        if unit_pattern:
            patterns.append(rf"(\d+(?:\.\d+)?)\s*{unit_pattern}\b")
            if _is_temperature_unit(unit):
                patterns.append(rf"(\d+(?:\.\d+)?)\s*(?:°\s*F|deg\.?\s*F)\b")
        for hint in hints:
            if len(hint) >= 3 and hint.replace("/", "").replace("-", "").isalpha():
                patterns.append(
                    rf"(?:{re.escape(hint)}[^\d]{{0,40}})(\d+(?:\.\d+)?)"
                )
                patterns.append(
                    rf"(\d+(?:\.\d+)?)[^\d]{{0,20}}{re.escape(hint)}"
                )

        for pattern in patterns:
            for match in re.finditer(pattern, line, re.IGNORECASE):
                value = float(match.group(1))
                if _requires_capacity_label(requirement, unit or "") and not _CAPACITY_LABEL_RE.search(line):
                    continue
                if unit in ("kw/ton",) and not _line_matches_efficiency_field(line, requirement):
                    continue
                if not _in_sanity(value, unit or ""):
                    continue
                if _is_temperature_unit(unit) and not _line_has_temp_context(line, hints):
                    continue
                if _requires_warranty_context(requirement, unit) and not _line_matches_warranty_field(
                    line, requirement
                ):
                    continue
                observed_unit = _extract_trailing_unit(line, value)
                if not units_compatible(unit or requirement.unit, observed_unit, line):
                    continue
                score = _score_match(line, value, unit, hints, expected, requirement)
                if score < 0:
                    continue
                pos = context.find(line)
                candidates.append(
                    {
                        "value": value,
                        "evidence": line,
                        "score": score,
                        "page": page_at_position(context, max(pos, 0)),
                        "delta": abs(value - expected),
                    }
                )

    if not candidates:
        return None

    candidates.sort(key=lambda c: (-c["score"], c["delta"]))
    best = candidates[0]
    if best["score"] < 2.0:
        return None

    if not value_appears_with_unit(best["value"], requirement.unit, best["evidence"]):
        return None

    return best
