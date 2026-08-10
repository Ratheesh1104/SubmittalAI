"""Bootstrap submittal retrieval from the current spec's requirements."""

from __future__ import annotations

from models.requirement_item import RequirementItem
from models.retrieval_models import RetrievalResult
from retrieval.query_expander import build_bootstrap_queries, extract_terms

_MANUFACTURER_REQ_MARKERS = (
    "manufacturer", "basis of design", "approved", "equal",
)


class SubmittalContextPool:
    """Pre-fetch submittal chunks once per review; enrich per-requirement hits."""

    def __init__(self, chunks: dict[str, RetrievalResult]) -> None:
        self._chunks = chunks

    @classmethod
    def build(
        cls,
        search_fn,
        submittal_id: str,
        requirements: list[RequirementItem],
    ) -> "SubmittalContextPool":
        pool: dict[str, RetrievalResult] = {}
        for query in build_bootstrap_queries(requirements):
            for result in search_fn(query, submittal_id):
                existing = pool.get(result.chunk_id)
                if existing is None or result.score > existing.score:
                    pool[result.chunk_id] = result
        return cls(pool)

    def enrich(
        self,
        results: list[RetrievalResult],
        requirement: RequirementItem,
        extra_k: int = 4,
    ) -> list[RetrievalResult]:
        keywords = extract_terms(requirement.requirement_text)
        if requirement.unit:
            keywords.append(requirement.unit.lower())
        if requirement.expected_value:
            keywords.append(str(requirement.expected_value).lower())

        seen = {r.chunk_id for r in results}
        extras: list[tuple[float, RetrievalResult]] = []

        req_lower = requirement.requirement_text.lower()
        wants_manufacturer = any(m in req_lower for m in _MANUFACTURER_REQ_MARKERS)
        wants_casing = "casing" in req_lower

        for chunk in self._chunks.values():
            if chunk.chunk_id in seen:
                continue
            text_lower = chunk.text.lower()
            overlap = sum(1 for kw in keywords if kw in text_lower)
            if wants_manufacturer and "manufacturer:" in text_lower:
                overlap = max(overlap, 3)
            if wants_casing and "casing" in text_lower and "carbon" in text_lower:
                overlap = max(overlap, 3)
            if overlap >= 2 or (overlap >= 1 and len(keywords) <= 3):
                extras.append((overlap + chunk.score * 0.01, chunk))

        extras.sort(key=lambda x: x[0], reverse=True)
        merged = list(results)
        for _, chunk in extras[:extra_k]:
            merged.append(chunk)
        merged.sort(key=lambda x: x.score, reverse=True)
        return merged
