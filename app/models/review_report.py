"""Aggregated review report for a submittal vs. spec."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from models.compliance_verdict import ComplianceVerdict
from models.review_row import ReviewRow


@dataclass
class ReviewReport:
    report_id: str
    submittal_id: str
    spec_document_id: str
    verdicts: list[ComplianceVerdict]
    summary: dict[str, int]
    generated_at: datetime
    rows: list[ReviewRow] | None = None
