"""Example 8: Start the FastAPI server.

Run from project root:
    cd app && uvicorn api.main:app --reload

Or:
    python examples/08_api.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> None:
    app_dir = Path(__file__).resolve().parent.parent / "app"
    print("Starting API at http://127.0.0.1:8000")
    print("Endpoints:")
    print("  POST /ingest   — upload PDF (document_type=SPEC|SUBMITTAL)")
    print("  POST /review   — {\"submittal_id\": \"...\", \"spec_document_id\": \"...\"}")
    print("  GET  /report/{report_id}")
    subprocess.run(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(app_dir),
        check=False,
    )


if __name__ == "__main__":
    main()
