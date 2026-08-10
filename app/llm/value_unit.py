"""Shared numeric value / unit parsing for cell and line text."""

from __future__ import annotations

import re

_VALUE_UNIT_RE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*([A-Za-z°/.%-]{0,20})")


def split_value_unit(text: str) -> tuple[float | None, str]:
    """Extract the first numeric value and its trailing unit token from text."""
    if not text:
        return None, ""
    match = _VALUE_UNIT_RE.search(text.strip())
    if not match:
        return None, ""
    try:
        value = float(match.group(1).replace(",", ""))
    except ValueError:
        return None, ""
    unit = (match.group(2) or "").strip().lower()
    return value, unit
