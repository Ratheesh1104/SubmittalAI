"""Flat row for spreadsheet export."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ReviewRow:
    spec_requirement: str
    spec_ref_page: int
    submittal_value: str
    submittal_ref_page: int
    status: str
    comments: str
    equipment_tag: str | None = None
