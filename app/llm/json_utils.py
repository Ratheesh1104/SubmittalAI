"""Parse JSON from LLM responses that may include markdown fences."""

from __future__ import annotations

import json
import re


_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def extract_json_text(raw: str) -> str:
    text = raw.strip()
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    start = min(
        (i for i in (text.find("["), text.find("{")) if i >= 0),
        default=-1,
    )
    if start > 0:
        return text[start:].strip()
    return text


def parse_json(raw: str):
    return json.loads(extract_json_text(raw))
