"""Example 1: Compliance data models."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from models.compliance_verdict import ComplianceVerdict
from models.requirement_item import RequirementItem
from models.review_report import ReviewReport


def main() -> None:
    req = RequirementItem(
        requirement_id="req-001",
        spec_parent_id="parent-001",
        section_number="2.4.2",
        requirement_text="Filter media shall have MERV rating >= 13",
        requirement_type="numeric",
        comparison_operator=">=",
        expected_value="13",
        unit="MERV",
    )
    verdict = ComplianceVerdict(
        verdict_id="ver-001",
        requirement_id=req.requirement_id,
        submittal_id="sub-001",
        status="PASS",
        confidence=0.98,
        evidence_text="MERV 14 filter media",
        evidence_page=3,
        reasoning="Submittal exceeds minimum MERV 13 requirement.",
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
    print(f"Requirement: {req.requirement_text}")
    print(f"Verdict: {verdict.status} (confidence={verdict.confidence})")
    print(f"Report summary: {report.summary}")


if __name__ == "__main__":
    main()
