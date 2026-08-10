"""Live-model determinism check: run the same requirement/context pair
against the configured LLM N times and diff the results.

Not a pytest test — this calls the real, configured provider (LLM_PROVIDER
in .env) and costs real API usage, so it's meant to be run on demand:

    python scripts/determinism_check.py [N]

Reproduces three of the exact rows from the live-run bug report (refrigerant
alternate value, manufacturer experience, warranty form) to check whether
non-determinism at the model layer explains why the same document can
produce different verdicts across runs.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from llm.compliance_checker import ComplianceChecker
from llm.config import load_llm_config
from llm.factory import build_llm_client
from models.requirement_item import RequirementItem
from retrieval.config import ComplianceConfig

CASES = [
    (
        RequirementItem(
            requirement_id="det-refrigerant",
            spec_parent_id="spec-det",
            section_number="23 64 16",
            requirement_text="Refrigerant: R-134a (or R-513A, low-GWP alternative accepted).",
            requirement_type="material",
            expected_value="R-134a",
            comparison_operator=None,
            unit=None,
            spec_page=9,
        ),
        "--- Page 6 ---\nPRODUCT DATA\nRefrigerant: R-134a\nRefrigerant Charge: 285 lbs\n",
    ),
    (
        RequirementItem(
            requirement_id="det-experience",
            spec_parent_id="spec-det",
            section_number="23 64 16",
            requirement_text=(
                "Chiller manufacturer shall have produced comparable "
                "equipment for a minimum of 10 years."
            ),
            requirement_type="procedural",
            expected_value=None,
            comparison_operator=None,
            unit=None,
            spec_page=3,
        ),
        "--- Page 1 ---\nArctic Flow Industries has manufactured centrifugal "
        "chillers of this frame size since 2011 (15 years).\n",
    ),
    (
        RequirementItem(
            requirement_id="det-warranty-form",
            spec_parent_id="spec-det",
            section_number="23 64 16",
            requirement_text=(
                "Submit manufacturer's standard form agreeing to repair or "
                "replace components that fail in materials or workmanship."
            ),
            requirement_type="procedural",
            expected_value=None,
            comparison_operator=None,
            unit=None,
            spec_page=14,
        ),
        "--- Page 14 ---\nWARRANTY STATEMENT\nArctic Flow Industries warrants "
        "the AFC-425XR chiller against defects in material and workmanship "
        "for a period of two (2) years from date of substantial completion.\n",
    ),
]


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    llm_config = load_llm_config()
    if llm_config.provider == "mock":
        print(
            "LLM_PROVIDER=mock — this check is meaningless against the mock "
            "client (deterministic by construction). Set a real provider in "
            ".env first."
        )
        return

    print(
        f"provider={llm_config.provider} model={llm_config.compliance_check_model} "
        f"temperature={llm_config.temperature} runs_per_case={n}\n"
    )

    client = build_llm_client(llm_config)
    checker = ComplianceChecker(client, ComplianceConfig.from_llm(llm_config))

    any_mismatch = False
    for requirement, context in CASES:
        print(f"=== {requirement.requirement_id}: {requirement.requirement_text[:70]}")
        results = []
        for i in range(n):
            verdict = checker.check(
                requirement=requirement,
                submittal_context=context,
                page=1,
                submittal_id="det-check",
            )
            results.append((verdict.status, verdict.evidence_text))
            print(
                f"  run {i + 1}: status={verdict.status!r} confidence={verdict.confidence:.2f} "
                f"evidence={verdict.evidence_text[:80]!r}"
            )

        status_counts = Counter(r[0] for r in results)
        if len(status_counts) > 1:
            any_mismatch = True
            print(f"  >>> INCONSISTENT STATUS across {n} runs: {dict(status_counts)}")
        else:
            print(f"  >>> status consistent ({results[0][0]}) across {n} runs")
        print()

    print("RESULT:", "INCONSISTENCIES FOUND" if any_mismatch else "fully consistent")


if __name__ == "__main__":
    main()
