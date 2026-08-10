"""Cross-row consistency checks after compliance review."""

from __future__ import annotations

import re

from models.compliance_verdict import ComplianceVerdict
from models.requirement_item import RequirementItem
from retrieval.query_expander import extract_terms


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _requirement_terms(requirement: RequirementItem) -> list[str]:
    terms = extract_terms(requirement.requirement_text)
    if requirement.unit:
        terms.append(requirement.unit.lower())
    if requirement.expected_value:
        terms.append(str(requirement.expected_value).lower())
    return terms


def apply_consistency_hints(
    requirements: list[RequirementItem],
    verdicts: list[ComplianceVerdict],
) -> list[ComplianceVerdict]:
    """Flag NEEDS_INFO rows where sibling checks already found related evidence."""
    req_map = {r.requirement_id: r for r in requirements}
    pooled = _normalize(
        " ".join(
            v.evidence_text
            for v in verdicts
            if v.status in ("PASS", "FAIL")
            and v.evidence_text
            and v.evidence_text != "No matching submittal evidence found."
        )
    )

    updated: list[ComplianceVerdict] = []
    for verdict in verdicts:
        if verdict.status != "NEEDS_INFO":
            updated.append(verdict)
            continue

        req = req_map.get(verdict.requirement_id)
        if not req or not pooled:
            updated.append(verdict)
            continue

        terms = _requirement_terms(req)
        hits = sum(1 for t in terms if t in pooled)
        if hits >= max(2, len(terms) // 2):
            note = (
                " [INCONSISTENCY: related submittal content found in other "
                "checks on this document — manual review recommended.]"
            )
            if note not in verdict.reasoning:
                verdict = ComplianceVerdict(
                    **{
                        **verdict.__dict__,
                        "reasoning": verdict.reasoning + note,
                    }
                )
        updated.append(verdict)
    return updated
