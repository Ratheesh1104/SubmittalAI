"""Example 2: Versioned prompt templates."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

PROMPTS = Path(__file__).resolve().parent.parent / "app" / "llm" / "prompts"


def main() -> None:
    extraction = (PROMPTS / "requirement_extraction_v1.txt").read_text(encoding="utf-8")
    compliance = (PROMPTS / "compliance_check_v1.txt").read_text(encoding="utf-8")

    rendered = (
        extraction.replace("{{ parent_id }}", "parent-abc")
        .replace("{{ section_number }}", "2.4.2")
        .replace("{{ content }}", "Filter media shall be MERV 13 minimum.")
    )
    print("--- Requirement extraction prompt (truncated) ---")
    print(rendered[:400], "...")
    print("\n--- Compliance check prompt requires strict JSON ---")
    print("Returns schema keys:", [line.strip() for line in compliance.splitlines() if '"status"' in line or '"confidence"' in line])


if __name__ == "__main__":
    main()
