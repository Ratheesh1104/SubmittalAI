"""Query normalization and HVAC abbreviation expansion."""

from __future__ import annotations

import re
from typing import Dict


class QueryProcessor:

    ENGINEERING_TERMS: Dict[str, str] = {
        "ahu": "air handling unit",
        "cfm": "cubic feet per minute",
        "fpm": "feet per minute",
        "esp": "external static pressure",
        "rpm": "revolutions per minute",
        "kw": "kilowatt",
        "tr": "ton refrigeration",
        "dx": "direct expansion",
        "vfd": "variable frequency drive",
        "hvac": "heating ventilation air conditioning",
    }

    @staticmethod
    def normalize_whitespace(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def remove_special_characters(text: str) -> str:
        return re.sub(r"[^a-zA-Z0-9\s\-]", " ", text)

    def expand_abbreviations(self, text: str) -> str:
        words = []
        for word in text.split():
            key = word.lower()
            words.append(self.ENGINEERING_TERMS.get(key, word))
        return " ".join(words)

    def process(self, query: str) -> str:
        query = query.lower()
        query = self.remove_special_characters(query)
        query = self.normalize_whitespace(query)
        query = self.expand_abbreviations(query)
        return self.normalize_whitespace(query)
