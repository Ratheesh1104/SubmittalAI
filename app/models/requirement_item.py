"""Atomic, checkable requirement extracted from spec prose."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


RequirementType = Literal["numeric", "boolean", "material", "procedural"]


@dataclass
class RequirementItem:
    requirement_id: str
    spec_parent_id: str
    section_number: str
    requirement_text: str
    requirement_type: RequirementType
    comparison_operator: str | None
    expected_value: str | None
    unit: str | None
    spec_page: int = 0
