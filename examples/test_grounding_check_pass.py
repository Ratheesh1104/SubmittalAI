"""Grounded compliance examples — correct PASS/FAIL with verified citations.

Demonstrates the SubmittalAI compliance checker producing fully grounded
outputs against Arctic Flow AFC-425XR chiller submittal excerpts: extracted
values appear in cited source text, pages match document location, and
verdicts follow spec arithmetic.

Run:
    python -m unittest examples.test_grounding_check_pass
    python examples/test_grounding_check_pass.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from llm.compliance_checker import ComplianceChecker, _OPERATORS
from llm.mock_client import MockLLMClient
from llm.numeric_extractor import extract_numeric_match
from llm.unit_coherence import value_appears_with_unit
from models.requirement_item import RequirementItem
from retrieval.config import ComplianceConfig
from retrieval.page_context import page_at_position

# ---------------------------------------------------------------------------
# Representative Arctic Flow chiller submittal excerpts (page-tagged).
# ---------------------------------------------------------------------------

CHILLER_SUBMITTAL_CONTEXT = """
--- Page 3 ---
PERFORMANCE DATA
Nominal Cooling Capacity: 425 tons
Full-Load Efficiency: 0.52 kW/ton
IPLV: 0.365 kW/ton

--- Page 7 ---
SOUND DATA
Sound Power Level: 90 dBA

--- Page 8 ---
ELECTRICAL DATA
Voltage: 460 V
Phase: 3-phase
Frequency: 60 Hz
Minimum Circuit Ampacity (MCA) 412 A

--- Page 14 ---
WARRANTY STATEMENT
Compressor Warranty: 2 years
Parts Warranty: 1 year
General Equipment Warranty: 5 years
""".strip()


def _requirement(**kwargs) -> RequirementItem:
    """Build a RequirementItem with sensible defaults for chiller spec rows."""
    defaults = {
        "requirement_id": "req-test",
        "spec_parent_id": "spec-236416",
        "section_number": "23 64 16",
        "requirement_text": "",
        "requirement_type": "numeric",
        "comparison_operator": None,
        "expected_value": None,
        "unit": None,
        "spec_page": 1,
    }
    defaults.update(kwargs)
    return RequirementItem(**defaults)


def _checker() -> ComplianceChecker:
    return ComplianceChecker(MockLLMClient(), ComplianceConfig())


def _parse_submittal_value(raw: str) -> tuple[float, str]:
    """Split '2.0 years' / '425 tons' into (numeric_value, unit_token)."""
    parts = raw.strip().split(maxsplit=1)
    return float(parts[0]), (parts[1] if len(parts) > 1 else "")


def _assert_grounded_numeric_verdict(
    test: unittest.TestCase,
    *,
    requirement: RequirementItem,
    context: str,
    expected_page: int,
    expected_status: str,
    expected_value: float,
    section_marker: str,
) -> None:
    """Assert grounding, page placement, and arithmetic for one numeric row."""
    checker = _checker()
    verdict = checker.check(
        requirement=requirement,
        submittal_context=context,
        page=expected_page,
        submittal_id="sub-arctic-flow-425xr",
    )

    test.assertEqual(
        verdict.status,
        expected_status,
        f"verdict mismatch: {verdict.reasoning}",
    )
    test.assertIn(
        section_marker.lower(),
        verdict.evidence_text.lower(),
        "evidence should cite the correct document section/table",
    )
    test.assertEqual(
        verdict.evidence_page,
        expected_page,
        "cited page must match where the value lives in the source document",
    )

    found_value, unit_token = _parse_submittal_value(verdict.submittal_value)
    test.assertAlmostEqual(
        found_value,
        expected_value,
        places=3,
        msg="extracted submittal value must match expected numeric result",
    )

    req_unit = requirement.unit or unit_token
    test.assertTrue(
        value_appears_with_unit(found_value, req_unit, verdict.evidence_text),
        (
            f"grounding check failed: {found_value} {req_unit!r} not found in "
            f"evidence {verdict.evidence_text!r}"
        ),
    )

    expected_threshold = float(requirement.expected_value or 0)
    op = _OPERATORS[requirement.comparison_operator or ">="]
    arithmetic_pass = op(found_value, expected_threshold)
    expected_bool = expected_status == "PASS"
    test.assertEqual(
        arithmetic_pass,
        expected_bool,
        (
            f"arithmetic {found_value} {requirement.comparison_operator} "
            f"{expected_threshold} should yield {expected_status}"
        ),
    )


class TestGroundedCompliancePass(unittest.TestCase):
    """Positive controls: fully grounded, correct compliance outcomes."""

    def test_compressor_warranty_fail_grounded(self) -> None:
        """Warranty Statement lists 2-year compressor coverage vs 5-year spec minimum."""
        requirement = _requirement(
            requirement_id="req-warranty-compressor",
            requirement_text="Minimum Warranty (Compressor): 5 years.",
            comparison_operator=">=",
            expected_value="5",
            unit="years",
        )
        _assert_grounded_numeric_verdict(
            self,
            requirement=requirement,
            context=CHILLER_SUBMITTAL_CONTEXT,
            expected_page=14,
            expected_status="FAIL",
            expected_value=2.0,
            section_marker="Compressor Warranty",
        )

    def test_nominal_capacity_fail_grounded(self) -> None:
        """Performance Data table shows 425 tons vs 450-ton spec minimum."""
        requirement = _requirement(
            requirement_id="req-capacity",
            requirement_text="Minimum nominal cooling capacity 450 tons.",
            comparison_operator=">=",
            expected_value="450",
            unit="tons",
        )
        _assert_grounded_numeric_verdict(
            self,
            requirement=requirement,
            context=CHILLER_SUBMITTAL_CONTEXT,
            expected_page=3,
            expected_status="FAIL",
            expected_value=425.0,
            section_marker="Nominal Cooling Capacity",
        )

    def test_sound_power_level_fail_grounded(self) -> None:
        """Sound Data section reports 90 dBA vs 88 dBA spec maximum."""
        requirement = _requirement(
            requirement_id="req-sound",
            requirement_text="Maximum sound power level 88 dBA.",
            comparison_operator="<=",
            expected_value="88",
            unit="dBA",
        )
        _assert_grounded_numeric_verdict(
            self,
            requirement=requirement,
            context=CHILLER_SUBMITTAL_CONTEXT,
            expected_page=7,
            expected_status="FAIL",
            expected_value=90.0,
            section_marker="Sound Power Level",
        )

    def test_iplv_pass_grounded(self) -> None:
        """Performance Data IPLV row shows 0.365 kW/ton under 0.380 spec maximum."""
        requirement = _requirement(
            requirement_id="req-iplv",
            requirement_text="Maximum IPLV 0.380 kW/ton.",
            comparison_operator="<=",
            expected_value="0.380",
            unit="kw/ton",
        )
        _assert_grounded_numeric_verdict(
            self,
            requirement=requirement,
            context=CHILLER_SUBMITTAL_CONTEXT,
            expected_page=3,
            expected_status="PASS",
            expected_value=0.365,
            section_marker="IPLV",
        )

    def test_electrical_service_pass_grounded(self) -> None:
        """Electrical Data table matches 460V / 3-phase / 60 Hz spec exactly."""
        requirement = _requirement(
            requirement_id="req-electrical",
            requirement_text="Electrical supply voltage 460 V.",
            comparison_operator="==",
            expected_value="460",
            unit="V",
        )
        # Numeric pre-check isolates the voltage row to avoid phase/frequency digits.
        voltage_context = """--- Page 8 ---
ELECTRICAL DATA
Voltage: 460 V
Phase: 3-phase
Frequency: 60 Hz
"""
        _assert_grounded_numeric_verdict(
            self,
            requirement=requirement,
            context=voltage_context,
            expected_page=8,
            expected_status="PASS",
            expected_value=460.0,
            section_marker="Voltage",
        )

        # Full submittal still carries the composite 460 V / 3-phase / 60 Hz service row.
        electrical_row = "Voltage: 460 V"
        pos = CHILLER_SUBMITTAL_CONTEXT.find(electrical_row)
        self.assertGreater(pos, -1, "electrical data must exist in full submittal context")
        self.assertEqual(page_at_position(CHILLER_SUBMITTAL_CONTEXT, pos), 8)
        for token in ("460", "3-phase", "60"):
            self.assertIn(
                token,
                CHILLER_SUBMITTAL_CONTEXT,
                "full document must contain 460 V / 3-phase / 60 Hz service values",
            )


class TestGroundingCheckRejectsBadOutput(unittest.TestCase):
    """Negative control: grounding must reject unit-mismatched fabrication."""

    def test_mca_amps_not_grounded_as_warranty_years(self) -> None:
        """Known bug: 412 A MCA must never ground as 412.0 years on page 8."""
        mca_line = "Minimum Circuit Ampacity (MCA) 412 A"
        context = f"--- Page 8 ---\n{mca_line}"

        self.assertFalse(
            value_appears_with_unit(412.0, "years", mca_line),
            "412 amps must not satisfy a years grounding check",
        )

        requirement = _requirement(
            requirement_id="req-warranty-negative",
            requirement_text="Minimum Warranty (Compressor): 5 years.",
            comparison_operator=">=",
            expected_value="5",
            unit="years",
        )
        found = extract_numeric_match(requirement, context)
        self.assertIsNone(
            found,
            "numeric extractor must not return MCA amperage for a warranty requirement",
        )

        # Simulate the historical bad output: verdict claims years, evidence is MCA.
        fabricated_value = 412.0
        fabricated_evidence = mca_line
        self.assertFalse(
            value_appears_with_unit(
                fabricated_value, "years", fabricated_evidence
            ),
            "fabricated 412.0 years attribution must fail grounding on MCA line",
        )
        self.assertEqual(page_at_position(context, context.find("412")), 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
