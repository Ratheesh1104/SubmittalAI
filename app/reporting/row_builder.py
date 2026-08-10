"""Build flat export rows from requirements, verdicts, and parent metadata."""

from __future__ import annotations

from models.compliance_verdict import ComplianceVerdict
from models.requirement_item import RequirementItem
from models.review_row import ReviewRow
from storage.interfaces import ParentStore


EXPORT_HEADERS = (
    "Unit",
    "Spec Requirement",
    "Spec Ref (pg)",
    "Submittal Value",
    "Submittal Ref (pg)",
    "Status",
    "Comments",
)


def format_status(status: str) -> str:
    if status == "NEEDS_INFO":
        return "NEEDS INFO"
    return status


def format_page(page: int) -> str:
    return f"p.{page}" if page > 0 else ""


class RowBuilder:

    def __init__(self, parent_store: ParentStore) -> None:
        self._parent_store = parent_store

    def build(
        self,
        requirements: list[RequirementItem],
        verdicts: list[ComplianceVerdict],
    ) -> list[ReviewRow]:
        req_map = {r.requirement_id: r for r in requirements}
        rows: list[ReviewRow] = []

        for verdict in verdicts:
            req = req_map.get(verdict.requirement_id)
            spec_text = verdict.spec_requirement_text
            spec_page = verdict.spec_ref_page

            if not spec_text and req:
                spec_text = req.requirement_text
            if spec_page <= 0 and req:
                spec_page = req.spec_page
            if spec_page <= 0 and req:
                parent = self._parent_store.get(req.spec_parent_id)
                if parent:
                    spec_page = parent.page_start

            submittal_value = verdict.submittal_value or verdict.evidence_text
            rows.append(
                ReviewRow(
                    spec_requirement=spec_text,
                    spec_ref_page=spec_page,
                    submittal_value=submittal_value,
                    submittal_ref_page=verdict.evidence_page,
                    status=format_status(verdict.status),
                    comments=verdict.reasoning,
                    equipment_tag=verdict.equipment_tag,
                )
            )
        return rows

    @staticmethod
    def row_to_list(row: ReviewRow) -> list[str]:
        return [
            row.equipment_tag or "",
            row.spec_requirement,
            format_page(row.spec_ref_page),
            row.submittal_value,
            format_page(row.submittal_ref_page),
            row.status,
            row.comments,
        ]
