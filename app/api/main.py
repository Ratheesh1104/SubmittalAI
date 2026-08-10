"""FastAPI application for submittal review."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from api.deps import AppContext, build_app_context

app = FastAPI(title="AI Submittal Review System")
# ponytail: wildcard origin for local demo; scope to the real frontend origin before production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
_context: AppContext = build_app_context()


class ReviewRequest(BaseModel):
    submittal_id: str
    spec_document_id: str


class IngestResponse(BaseModel):
    document_id: str
    document_type: str


@app.post("/ingest", response_model=IngestResponse)
async def ingest(
    document_type: Literal["SPEC", "SUBMITTAL"] = Form(...),
    file: UploadFile = File(...),
) -> IngestResponse:
    suffix = Path(file.filename or "document.pdf").suffix or ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)

    try:
        document_id = _context.ingestion.ingest(tmp_path, document_type)
    finally:
        tmp_path.unlink(missing_ok=True)

    return IngestResponse(document_id=document_id, document_type=document_type)


@app.post("/review")
async def review(body: ReviewRequest) -> dict:
    report = _context.review_orchestrator.run(
        submittal_id=body.submittal_id,
        spec_document_id=body.spec_document_id,
    )
    return _context.report_builder.to_json(report)


@app.get("/report/{report_id}")
async def get_report(report_id: str) -> dict:
    report = _get_report_or_404(report_id)
    return _context.report_builder.to_json(report)


@app.get("/report/{report_id}/csv")
async def download_report_csv(report_id: str) -> Response:
    report = _get_report_or_404(report_id)
    if not report.verdicts:
        raise HTTPException(
            status_code=404,
            detail="Report has no verdicts to export.",
        )
    content = _context.report_builder.to_csv(report)
    filename = f"submittal_review_{report_id[:8]}.csv"
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/report/{report_id}/xlsx")
async def download_report_xlsx(report_id: str) -> Response:
    report = _get_report_or_404(report_id)
    if not report.verdicts:
        raise HTTPException(
            status_code=404,
            detail="Report has no verdicts to export.",
        )
    content = _context.report_builder.to_xlsx(report)
    filename = f"submittal_review_{report_id[:8]}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _get_report_or_404(report_id: str):
    report = _context.report_store.get(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return report
