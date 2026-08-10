"""Example 4: ComplianceChecker — deterministic numeric pre-check."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from llm.compliance_checker import ComplianceChecker
from llm.config import load_llm_config
from llm.factory import build_llm_client
from models.requirement_item import RequirementItem
from retrieval.config import ComplianceConfig


def main() -> None:
    requirement = RequirementItem(
        requirement_id="req-001",
        spec_parent_id="parent-001",
        section_number="2.4.2",
        requirement_text="MERV rating >= 13",
        requirement_type="numeric",
        comparison_operator=">=",
        expected_value="13",
        unit="MERV",
    )
    llm_config = load_llm_config()
    checker = ComplianceChecker(
        build_llm_client(llm_config),
        ComplianceConfig.from_llm(llm_config),
    )

    pass_verdict = checker.check(
        requirement,
        submittal_context="The filter is rated MERV 14 per manufacturer data.",
        page=3,
        submittal_id="sub-001",
    )
    fail_verdict = checker.check(
        requirement,
        submittal_context="The filter is rated MERV 11.",
        page=5,
        submittal_id="sub-001",
    )

    print(f"PASS case: {pass_verdict.status} — {pass_verdict.evidence_text}")
    print(f"FAIL case: {fail_verdict.status} — {fail_verdict.evidence_text}")


if __name__ == "__main__":
    main()
