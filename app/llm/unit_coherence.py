"""Ensure extracted numbers use a unit compatible with the requirement and evidence line."""

from __future__ import annotations

import re

# Unit families — a value may only be taken from a line in a compatible family.
_UNIT_FAMILIES: dict[str, frozenset[str]] = {
    "time": frozenset({"year", "years", "yr", "yrs", "month", "months", "mo"}),
    "current": frozenset({"a", "amp", "amps", "amperes", "ampacity", "mca", "mocp"}),
    "capacity": frozenset({"ton", "tons", "btu", "btuh", "kw", "kw/ton"}),
    "temperature": frozenset({"f", "degf", "°f", "deg", "c", "degc", "°c"}),
    "sound": frozenset({"dba", "db", "nc"}),
    "efficiency": frozenset({"kw/ton", "seer", "seer2", "eer", "cop"}),
}

# Line markers that imply a family even when the captured unit token is missing/wrong.
_FAMILY_LINE_MARKERS: dict[str, tuple[str, ...]] = {
    "time": ("warranty", "warranted", "year warranty", "years warranty"),
    "current": (
        "ampacity", "mca", "mocp", "minimum circuit", "maximum overcurrent",
        "amperes", " amps", " amp ",
    ),
    "capacity": ("capacity", "tonnage", "cooling capacity", "nominal cooling"),
    "temperature": ("temperature", "temp", "leaving water", "entering water", "lwt", "ewt"),
    "sound": ("sound", "noise", "dba", "octave"),
    "efficiency": ("efficiency", "iplv", "full-load", "full load", "kw/ton"),
}

_CONFLICTING_FAMILIES: dict[str, frozenset[str]] = {
    "time": frozenset({"current"}),
    "current": frozenset({"time"}),
}


def _normalize_unit_token(unit: str | None) -> str:
    if not unit:
        return ""
    token = unit.strip().lower().replace(" ", "")
    if token in ("°f", "deg.f", "degreesf", "degf"):
        return "degf"
    if token in ("°c", "deg.c"):
        return "degc"
    return token


def unit_family(unit: str | None) -> str | None:
    token = _normalize_unit_token(unit)
    if not token:
        return None
    for family, members in _UNIT_FAMILIES.items():
        if token in members:
            return family
    return None


def _line_family_hints(line: str) -> set[str]:
    lower = line.lower()
    hints: set[str] = set()
    for family, markers in _FAMILY_LINE_MARKERS.items():
        if any(marker in lower for marker in markers):
            hints.add(family)
    return hints


def units_compatible(
    required_unit: str | None,
    observed_unit: str | None,
    line: str,
) -> bool:
    """True when the observed unit/line context matches the required unit family."""
    req_family = unit_family(required_unit)
    if not req_family:
        return True

    obs_token = _normalize_unit_token(observed_unit)
    obs_family = unit_family(obs_token) if obs_token else None
    line_hints = _line_family_hints(line)

    conflicts = _CONFLICTING_FAMILIES.get(req_family, frozenset())
    if conflicts & line_hints:
        return False
    if obs_family and obs_family in conflicts:
        return False

    if obs_family == req_family:
        return True

    if req_family in line_hints:
        return True

    req_token = _normalize_unit_token(required_unit)
    if req_token and req_token in line.lower():
        return True

    # Require explicit time markers when looking for years — bare numbers are not enough.
    if req_family == "time":
        if re.search(r"\b\d+\s*(?:year|years|yr|yrs)\b", line, re.IGNORECASE):
            return req_family in line_hints or "warranty" in line.lower()
        if re.search(r"\(\d+\)\s*(?:year|years)\b", line, re.IGNORECASE):
            return req_family in line_hints or "warranty" in line.lower()
        return False

    if obs_family and obs_family != req_family:
        return False

    if not obs_token and not obs_family:
        return False

    return obs_family == req_family


def value_appears_with_unit(value: float, required_unit: str | None, line: str) -> bool:
    """Verify the numeric value is present with a compatible unit/context in the line."""
    int_val = int(value) if value == int(value) else None
    value_pattern = re.escape(str(int(value)) if value == int(value) else str(value))
    if int_val is not None and re.search(
        rf"\({int_val}\)\s*(?:year|years)\b", line, re.IGNORECASE
    ):
        return units_compatible(required_unit, "years", line)
    if not re.search(rf"\b{value_pattern}\b", line) and not re.search(
        rf"\({value_pattern}\)", line
    ):
        return False
    return units_compatible(required_unit, None, line) or units_compatible(
        required_unit,
        _extract_unit_after_value(value, line),
        line,
    )


def _extract_unit_after_value(value: float, line: str) -> str | None:
    value_pattern = re.escape(str(int(value)) if value == int(value) else str(value))
    match = re.search(
        rf"\b{value_pattern}\s*([A-Za-z°/.%-]{{1,12}})\b",
        line,
        re.IGNORECASE,
    )
    return match.group(1) if match else None
