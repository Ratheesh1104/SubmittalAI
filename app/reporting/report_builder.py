"""Format review reports for export."""

from __future__ import annotations

import csv
import io
from datetime import datetime

from models.review_report import ReviewReport
from reporting.row_builder import EXPORT_HEADERS, RowBuilder


class ReportBuilder:

    def __init__(self, row_builder: RowBuilder | None = None) -> None:
        self._row_builder = row_builder

    def to_json(self, report: ReviewReport) -> dict:
        rows = report.rows or []
        return {
            "report_id": report.report_id,
            "submittal_id": report.submittal_id,
            "spec_document_id": report.spec_document_id,
            "summary": report.summary,
            "generated_at": report.generated_at.isoformat(),
            "verdicts": [
                {
                    "verdict_id": v.verdict_id,
                    "requirement_id": v.requirement_id,
                    "submittal_id": v.submittal_id,
                    "status": v.status,
                    "confidence": v.confidence,
                    "evidence_text": v.evidence_text,
                    "evidence_page": v.evidence_page,
                    "submittal_value": v.submittal_value,
                    "spec_requirement_text": v.spec_requirement_text,
                    "spec_ref_page": v.spec_ref_page,
                    "reasoning": v.reasoning,
                    "reviewed_at": v.reviewed_at.isoformat(),
                    "equipment_tag": v.equipment_tag,
                }
                for v in report.verdicts
            ],
            "rows": [
                {
                    "spec_requirement": r.spec_requirement,
                    "spec_ref_page": r.spec_ref_page,
                    "submittal_value": r.submittal_value,
                    "submittal_ref_page": r.submittal_ref_page,
                    "status": r.status,
                    "comments": r.comments,
                    "equipment_tag": r.equipment_tag,
                }
                for r in rows
            ],
        }

    def to_csv(self, report: ReviewReport) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(EXPORT_HEADERS)
        for row in self._export_rows(report):
            writer.writerow(RowBuilder.row_to_list(row))
        return buffer.getvalue()

    def to_xlsx(self, report: ReviewReport) -> bytes:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "Submittal Review"

        header_font = Font(bold=True)
        for col, header in enumerate(EXPORT_HEADERS, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font

        for row_idx, row in enumerate(self._export_rows(report), start=2):
            for col_idx, value in enumerate(RowBuilder.row_to_list(row), start=1):
                ws.cell(row=row_idx, column=col_idx, value=value)

        widths = (10, 45, 12, 40, 14, 12, 50)
        for col, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(col)].width = width

        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()

    def _export_rows(self, report: ReviewReport):
        if report.rows:
            return report.rows
        from reporting.row_builder import format_status
        from models.review_row import ReviewRow

        return [
            ReviewRow(
                spec_requirement=v.spec_requirement_text,
                spec_ref_page=v.spec_ref_page,
                submittal_value=v.submittal_value or v.evidence_text,
                submittal_ref_page=v.evidence_page,
                status=format_status(v.status),
                comments=v.reasoning,
                equipment_tag=v.equipment_tag,
            )
            for v in report.verdicts
        ]

    def to_docx(self, report: ReviewReport) -> bytes:
        raise NotImplementedError("DOCX export is not implemented in this prototype pass.")

    def to_pdf(self, report: ReviewReport) -> bytes:
        raise NotImplementedError("PDF export is not implemented in this prototype pass.")
