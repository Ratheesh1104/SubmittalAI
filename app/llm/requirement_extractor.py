"""Extract atomic requirements from spec parent documents."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path

from llm.client import LLMClient
from llm.json_utils import parse_json
from models.parent_document import ParentDocument
from models.requirement_item import RequirementItem
from retrieval.config import ComplianceConfig


def _find_spec_page(parent: ParentDocument, requirement_text: str) -> int:
    """Best-effort page within parent content; falls back to page_start."""
    snippet = requirement_text[:60].strip().lower()
    if not snippet:
        return parent.page_start

    content_lower = parent.content.lower()
    if snippet in content_lower:
        return parent.page_start

    return parent.page_start


class RequirementExtractor:

    PROMPT_PATH = Path(__file__).parent / "prompts" / "requirement_extraction_v1.txt"

    def __init__(
        self,
        llm: LLMClient,
        config: ComplianceConfig,
        db_path: Path,
    ) -> None:
        self._llm = llm
        self._config = config
        self._db_path = db_path
        self._init_cache()

    def _init_cache(self) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS requirement_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
                """
            )

    def extract(self, parent: ParentDocument) -> list[RequirementItem]:
        cache_key = f"{parent.parent_id}:{parent.content_hash}"
        cached = self._load_cache(cache_key)
        if cached is not None:
            return self._attach_spec_pages(cached, parent)

        prompt = self._render_prompt(parent)
        raw = self._llm.complete(
            prompt,
            model=self._config.requirement_extraction_model,
        )
        items = self._parse_response(raw, parent)
        items = self._attach_spec_pages(items, parent)
        self._save_cache(cache_key, items)
        return items

    @staticmethod
    def _attach_spec_pages(
        items: list[RequirementItem],
        parent: ParentDocument,
    ) -> list[RequirementItem]:
        enriched: list[RequirementItem] = []
        for item in items:
            spec_page = item.spec_page or _find_spec_page(parent, item.requirement_text)
            enriched.append(
                RequirementItem(
                    requirement_id=item.requirement_id,
                    spec_parent_id=item.spec_parent_id,
                    section_number=item.section_number,
                    requirement_text=item.requirement_text,
                    requirement_type=item.requirement_type,
                    comparison_operator=item.comparison_operator,
                    expected_value=item.expected_value,
                    unit=item.unit,
                    spec_page=spec_page,
                )
            )
        return enriched

    def _render_prompt(self, parent: ParentDocument) -> str:
        template = self.PROMPT_PATH.read_text(encoding="utf-8")
        return (
            template.replace("{{ parent_id }}", parent.parent_id)
            .replace("{{ section_number }}", parent.section_number)
            .replace("{{ content }}", parent.content)
        )

    def _parse_response(
        self,
        raw: str,
        parent: ParentDocument,
    ) -> list[RequirementItem]:
        data = parse_json(raw)
        items: list[RequirementItem] = []
        for entry in data:
            items.append(
                RequirementItem(
                    requirement_id=entry.get("requirement_id") or str(uuid.uuid4()),
                    spec_parent_id=entry.get("spec_parent_id", parent.parent_id),
                    section_number=entry.get("section_number", parent.section_number),
                    requirement_text=entry["requirement_text"],
                    requirement_type=entry["requirement_type"],
                    comparison_operator=entry.get("comparison_operator"),
                    expected_value=entry.get("expected_value"),
                    unit=entry.get("unit"),
                    spec_page=parent.page_start,
                )
            )
        return items

    def _load_cache(self, cache_key: str) -> list[RequirementItem] | None:
        with sqlite3.connect(self._db_path) as conn:
            row = conn.execute(
                "SELECT payload FROM requirement_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if row is None:
            return None
        data = json.loads(row[0])
        return [
            RequirementItem(
                requirement_id=item["requirement_id"],
                spec_parent_id=item["spec_parent_id"],
                section_number=item["section_number"],
                requirement_text=item["requirement_text"],
                requirement_type=item["requirement_type"],
                comparison_operator=item.get("comparison_operator"),
                expected_value=item.get("expected_value"),
                unit=item.get("unit"),
                spec_page=item.get("spec_page", 0),
            )
            for item in data
        ]

    def _save_cache(self, cache_key: str, items: list[RequirementItem]) -> None:
        payload = json.dumps([item.__dict__ for item in items])
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO requirement_cache (cache_key, payload) VALUES (?, ?)",
                (cache_key, payload),
            )
