"""Persist and retrieve generated review reports."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from models.compliance_verdict import ComplianceVerdict
from models.review_report import ReviewReport
from models.review_row import ReviewRow


class ReportStore:

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS review_reports (
                    report_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    generated_at TEXT NOT NULL
                )
                """
            )

    def save(self, report: ReviewReport) -> None:
        payload = json.dumps(self._serialize(report))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO review_reports
                (report_id, payload, generated_at)
                VALUES (?, ?, ?)
                """,
                (report.report_id, payload, report.generated_at.isoformat()),
            )

    def get(self, report_id: str) -> ReviewReport | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM review_reports WHERE report_id = ?",
                (report_id,),
            ).fetchone()
        if row is None:
            return None
        return self._deserialize(json.loads(row[0]))

    @staticmethod
    def _serialize(report: ReviewReport) -> dict:
        return {
            "report_id": report.report_id,
            "submittal_id": report.submittal_id,
            "spec_document_id": report.spec_document_id,
            "summary": report.summary,
            "generated_at": report.generated_at.isoformat(),
            "verdicts": [
                {
                    **v.__dict__,
                    "reviewed_at": v.reviewed_at.isoformat(),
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
                for r in (report.rows or [])
            ],
        }

    @staticmethod
    def _deserialize(data: dict) -> ReviewReport:
        verdicts = [
            ComplianceVerdict(
                verdict_id=v["verdict_id"],
                requirement_id=v["requirement_id"],
                submittal_id=v["submittal_id"],
                status=v["status"],
                confidence=v["confidence"],
                evidence_text=v["evidence_text"],
                evidence_page=v["evidence_page"],
                reasoning=v["reasoning"],
                reviewed_at=datetime.fromisoformat(v["reviewed_at"]),
                submittal_value=v.get("submittal_value", ""),
                spec_requirement_text=v.get("spec_requirement_text", ""),
                spec_ref_page=v.get("spec_ref_page", 0),
                equipment_tag=v.get("equipment_tag"),
            )
            for v in data["verdicts"]
        ]
        rows = [
            ReviewRow(
                spec_requirement=r["spec_requirement"],
                spec_ref_page=r["spec_ref_page"],
                submittal_value=r["submittal_value"],
                submittal_ref_page=r["submittal_ref_page"],
                status=r["status"],
                comments=r["comments"],
                equipment_tag=r.get("equipment_tag"),
            )
            for r in data.get("rows", [])
        ]
        return ReviewReport(
            report_id=data["report_id"],
            submittal_id=data["submittal_id"],
            spec_document_id=data["spec_document_id"],
            verdicts=verdicts,
            summary=data["summary"],
            generated_at=datetime.fromisoformat(data["generated_at"]),
            rows=rows or None,
        )
