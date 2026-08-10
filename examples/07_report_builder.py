"""Example 6: ReportBuilder JSON export."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from models.compliance_verdict import ComplianceVerdict
from models.review_report import ReviewReport
from reporting.report_builder import ReportBuilder


def main() -> None:
    verdict = ComplianceVerdict(
        verdict_id="ver-001",
        requirement_id="req-001",
        submittal_id="sub-001",
        status="PASS",
        confidence=0.98,
        evidence_text="MERV 14 filter media",
        evidence_page=3,
        reasoning="Exceeds MERV 13 minimum.",
        reviewed_at=datetime.now(timezone.utc),
    )
    report = ReviewReport(
        report_id="rpt-001",
        submittal_id="sub-001",
        spec_document_id="spec-001",
        verdicts=[verdict],
        summary={"pass": 1, "fail": 0, "needs_info": 0},
        generated_at=datetime.now(timezone.utc),
    )
    payload = ReportBuilder().to_json(report)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
