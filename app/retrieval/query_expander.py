"""Dynamic retrieval query generation from extracted spec requirements."""

from __future__ import annotations

import re
from collections import Counter

from models.requirement_item import RequirementItem

_STOP_WORDS = frozenset({
    "shall", "must", "provide", "include", "submittal", "section",
    "minimum", "maximum", "required", "requirement", "specified",
    "accordance", "following", "applicable", "contract", "documents",
    "manufacturer", "equipment", "system", "unit", "units", "with",
    "that", "this", "from", "have", "been", "will", "each", "all",
    "work", "materials", "products", "product", "under", "upon",
    "where", "when", "than", "into", "only", "also", "such", "other",
})

_MAX_BOOTSTRAP_QUERIES = 20
_MAX_PER_REQUIREMENT_QUERIES = 6


def extract_terms(text: str) -> list[str]:
    """Distinct searchable terms from requirement prose."""
    words = re.findall(r"\b[a-zA-Z0-9./-]{3,}\b", text.lower())
    seen: set[str] = set()
    terms: list[str] = []
    for word in words:
        if word in _STOP_WORDS or word in seen:
            continue
        seen.add(word)
        terms.append(word)
    return terms


def _headline(text: str, max_len: int = 120) -> str:
    """First requirement clause, trimmed for a focused search query."""
    clause = re.split(r"[.;]\s+", text.strip(), maxsplit=1)[0]
    if len(clause) <= max_len:
        return clause.strip()
    trimmed = clause[:max_len].rsplit(" ", 1)[0]
    return trimmed.strip()


def _dedupe_queries(queries: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for query in queries:
        key = query.lower().strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(query)
    return unique


def expand_queries(requirement: RequirementItem) -> list[str]:
    """Build query variants for one requirement — no domain hardcoding."""
    queries: list[str] = [requirement.requirement_text.strip()]
    terms = extract_terms(requirement.requirement_text)

    if terms:
        queries.append(" ".join(terms[:10]))
        if len(terms) > 4:
            queries.append(" ".join(terms[:5]))

    if requirement.expected_value and requirement.unit:
        queries.append(f"{requirement.expected_value} {requirement.unit}")
    elif requirement.expected_value:
        queries.append(str(requirement.expected_value))

    headline = _headline(requirement.requirement_text)
    if headline and headline.lower() != requirement.requirement_text.strip().lower():
        queries.append(headline)

    if requirement.section_number:
        queries.append(requirement.section_number)
        if terms:
            queries.append(f"{requirement.section_number} {' '.join(terms[:4])}")

    return _dedupe_queries(queries)[:_MAX_PER_REQUIREMENT_QUERIES]


def build_bootstrap_queries(
    requirements: list[RequirementItem],
    max_queries: int = _MAX_BOOTSTRAP_QUERIES,
) -> list[str]:
    """Pre-fetch submittal chunks using terms from the actual spec requirements."""
    if not requirements:
        return []

    queries: list[str] = []
    term_freq: Counter[str] = Counter()

    for requirement in requirements:
        for term in extract_terms(requirement.requirement_text):
            term_freq[term] += 1

    for requirement in requirements:
        if requirement.section_number:
            queries.append(requirement.section_number)

        if requirement.expected_value and requirement.unit:
            queries.append(f"{requirement.expected_value} {requirement.unit}")
        elif requirement.expected_value:
            queries.append(str(requirement.expected_value))

        terms = extract_terms(requirement.requirement_text)
        if not terms:
            continue

        # Prefer distinctive terms (rare across this spec) for better recall.
        ranked = sorted(
            terms,
            key=lambda t: (term_freq[t], -len(t)),
        )
        queries.append(" ".join(ranked[:8]))

        if requirement.section_number:
            queries.append(
                f"{requirement.section_number} {' '.join(ranked[:5])}"
            )

    # Cover-page fields (manufacturer, submitted-by) are generic across submittals.
    queries.append("manufacturer submitted by")

    return _dedupe_queries(queries)[:max_queries]
