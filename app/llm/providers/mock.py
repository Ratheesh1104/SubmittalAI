"""Mock LLM for local testing without API keys."""

from __future__ import annotations

import json
import re
import uuid


class MockLLMClient:

    def complete(self, prompt: str, *, model: str | None = None) -> str:
        if "Extract atomic" in prompt or "requirement_id" in prompt:
            return self._mock_requirements(prompt)
        return self._mock_compliance(prompt)

    def _mock_requirements(self, prompt: str) -> str:
        section_match = re.search(r"section_number:\s*(\S+)", prompt)
        parent_match = re.search(r'"spec_parent_id":\s*"([^"]+)"', prompt)
        section = section_match.group(1) if section_match else "0"
        parent_id = parent_match.group(1) if parent_match else str(uuid.uuid4())

        items = []
        if "MERV" in prompt.upper():
            items.append(
                {
                    "requirement_id": str(uuid.uuid4()),
                    "spec_parent_id": parent_id,
                    "section_number": section,
                    "requirement_text": "Filter media shall have MERV rating >= 13",
                    "requirement_type": "numeric",
                    "comparison_operator": ">=",
                    "expected_value": "13",
                    "unit": "MERV",
                }
            )
        if not items:
            items.append(
                {
                    "requirement_id": str(uuid.uuid4()),
                    "spec_parent_id": parent_id,
                    "section_number": section,
                    "requirement_text": "Submittal shall include manufacturer data",
                    "requirement_type": "procedural",
                    "comparison_operator": None,
                    "expected_value": None,
                    "unit": None,
                }
            )
        return json.dumps(items)

    @staticmethod
    def _submittal_excerpt(prompt: str) -> str:
        """Isolate retrieved submittal text — exclude schema examples in the prompt."""
        match = re.search(
            r"Submittal excerpt \(anchor page \d+\):\s*\n---\s*\n(.*?)\n---",
            prompt,
            re.DOTALL,
        )
        return match.group(1) if match else ""

    @staticmethod
    def _requirement_line(prompt: str) -> str:
        match = re.search(r"Requirement:\s*\n(.+?)(?:\n\n|$)", prompt, re.DOTALL)
        return match.group(1).strip() if match else ""

    def _mock_compliance(self, prompt: str) -> str:
        req_text = self._requirement_line(prompt)
        submittal_ctx = self._submittal_excerpt(prompt)

        merv_req = "merv" in req_text.lower() or re.search(
            r"unit:\s*MERV\b", prompt, re.IGNORECASE
        )
        merv_match = (
            re.search(r"\bMERV\s*(\d+)\b", submittal_ctx, re.IGNORECASE)
            if merv_req and submittal_ctx
            else None
        )
        if merv_match:
            value = int(merv_match.group(1))
            status = "PASS" if value >= 13 else "FAIL"
            return json.dumps(
                {
                    "status": status,
                    "confidence": 0.95,
                    "submittal_value": f"MERV {value} filter media",
                    "evidence_text": f"MERV {value} filter media",
                    "evidence_page": 1,
                    "reasoning": f"Submittal states MERV {value}; requirement is >= 13.",
                }
            )
        return json.dumps(
            {
                "status": "NEEDS_INFO",
                "confidence": 0.3,
                "submittal_value": "",
                "evidence_text": "No matching submittal evidence found.",
                "evidence_page": 1,
                "reasoning": "Submittal excerpt does not address this requirement.",
            }
        )
