"""Example 6: End-to-end ReviewOrchestrator (ingest → review → report).
END TO END DEMO:

TO RUN:
pip install -r requirements.txt
python examples/06_review_orchestrator.py   # end-to-end demo
cd app && uvicorn api.main:app --reload      # API at http://127.0.0.1:8000

"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import fitz

from api.deps import build_app_context
from reporting.report_builder import ReportBuilder


def _write_pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(str(path))
    doc.close()


def main() -> None:
    ctx = build_app_context()

    with tempfile.TemporaryDirectory() as tmp:
        spec_pdf = Path(tmp) / "spec.pdf"
        submittal_pdf = Path(tmp) / "submittal.pdf"

        _write_pdf(
            spec_pdf,
            ["2.4.2 Filter Section\nFilter media shall have MERV rating >= 13."],
        )
        _write_pdf(
            submittal_pdf,
            ["Filter Cut Sheet\nManufacturer: FilterX\nRated MERV 14 filter media."],
        )

        spec_id = ctx.ingestion.ingest(spec_pdf, "SPEC")
        submittal_id = ctx.ingestion.ingest(submittal_pdf, "SUBMITTAL")

        report = ctx.review_orchestrator.run(submittal_id, spec_id)
        payload = ReportBuilder().to_json(report)

        print(f"Report ID: {report.report_id}")
        print(f"Summary: {report.summary}")
        for verdict in payload["verdicts"]:
            print(
                f"  [{verdict['status']}] req={verdict['requirement_id']} "
                f"evidence=\"{verdict['evidence_text']}\" (p.{verdict['evidence_page']})"
            )


if __name__ == "__main__":
    main()

