"""Build parent documents by grouping pages on section headings."""

from __future__ import annotations

import re
import uuid
from typing import List

from models.parent_document import ParentDocument
from utils.hashing import content_hash

_SECTION_RE = re.compile(r"^(\d+(?:\.\d+)*)\s+.+$", re.MULTILINE)


class ParentBuilder:

    def build(
        self,
        pages: List[dict],
        document_id: str,
        document_type: str,
    ) -> List[ParentDocument]:
        if not pages:
            return []

        parents: List[ParentDocument] = []
        current_section = "0"
        current_pages: List[dict] = []

        def flush() -> None:
            if not current_pages:
                return
            parts = []
            for p in current_pages:
                if not p["text"].strip():
                    continue
                parts.append(f"---PAGE:{p['page_number']}---\n{p['text'].strip()}")
            content = "\n\n".join(parts)
            if not content.strip():
                return
            parents.append(
                ParentDocument(
                    parent_id=str(uuid.uuid4()),
                    document_id=document_id,
                    document_type=document_type,
                    section_number=current_section,
                    page_start=current_pages[0]["page_number"],
                    page_end=current_pages[-1]["page_number"],
                    content=content,
                    content_hash=content_hash(content),
                )
            )

        for page in pages:
            text = page.get("text", "").strip()
            section = self._detect_section(text) or current_section
            if current_pages and section != current_section:
                flush()
                current_pages = []
            current_section = section
            current_pages.append(page)

        flush()
        return parents

    @staticmethod
    def _detect_section(text: str) -> str | None:
        for line in text.splitlines()[:5]:
            match = _SECTION_RE.match(line.strip())
            if match:
                return match.group(1)
        return None
