"""Example 3: RequirementExtractor with caching."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from config import SQLITE_PATH
from llm.config import load_llm_config
from llm.factory import build_llm_client
from llm.requirement_extractor import RequirementExtractor
from models.parent_document import ParentDocument
from retrieval.config import ComplianceConfig
from utils.hashing import content_hash


def main() -> None:
    llm_config = load_llm_config()
    parent = ParentDocument(
        parent_id="parent-001",
        document_id="spec-001",
        document_type="SPEC",
        section_number="2.4.2",
        page_start=1,
        page_end=1,
        content="Section 2.4.2 Filter media shall have MERV rating >= 13.",
        content_hash=content_hash("Section 2.4.2 Filter media shall have MERV rating >= 13."),
    )
    extractor = RequirementExtractor(
        build_llm_client(llm_config),
        ComplianceConfig.from_llm(llm_config),
        SQLITE_PATH,
    )

    first = extractor.extract(parent)
    second = extractor.extract(parent)

    print(f"Extracted {len(first)} requirement(s)")
    for item in first:
        print(f"  - [{item.requirement_type}] {item.requirement_text}")
    print(f"Cache hit on re-run: {first[0].requirement_id == second[0].requirement_id}")


if __name__ == "__main__":
    main()
