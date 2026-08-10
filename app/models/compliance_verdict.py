"""Compliance verdict for a single requirement against a submittal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


VerdictStatus = Literal["PASS", "FAIL", "NEEDS_INFO"]


@dataclass
class ComplianceVerdict:
    verdict_id: str
    requirement_id: str
    submittal_id: str
    status: VerdictStatus
    confidence: float
    evidence_text: str
    evidence_page: int
    reasoning: str
    reviewed_at: datetime
    submittal_value: str = ""
    spec_requirement_text: str = ""
    spec_ref_page: int = 0
    equipment_tag: str | None = None
