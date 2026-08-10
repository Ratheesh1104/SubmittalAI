"""Deduplicate extracted requirements before compliance review."""

from __future__ import annotations

import re

from models.requirement_item import RequirementItem


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s>=<./-]", "", text)
    return text


def deduplicate_requirements(items: list[RequirementItem]) -> list[RequirementItem]:
    seen: dict[str, RequirementItem] = {}
    for item in items:
        key = _normalize(item.requirement_text)
        if key not in seen:
            seen[key] = item
    return list(seen.values())
