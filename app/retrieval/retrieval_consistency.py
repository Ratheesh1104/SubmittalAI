"""Detect low agreement across per-query retrieval and widen context."""

from __future__ import annotations

from models.retrieval_models import RetrievalResult


def _top_chunk_ids(results: list[RetrievalResult], top_n: int) -> set[str]:
    return {r.chunk_id for r in results[:top_n]}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


def query_retrieval_agreement(
    per_query_results: list[list[RetrievalResult]],
    top_n: int = 3,
) -> float:
    """Average pairwise Jaccard overlap of top chunk IDs across query result sets."""
    if len(per_query_results) < 2:
        return 1.0

    sets = [_top_chunk_ids(results, top_n) for results in per_query_results]
    pairs = 0
    total = 0.0
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            pairs += 1
            total += _jaccard(sets[i], sets[j])
    return total / pairs if pairs else 1.0


def merge_with_per_query_union(
    merged: list[RetrievalResult],
    per_query_results: list[list[RetrievalResult]],
    extra_per_query: int = 2,
) -> list[RetrievalResult]:
    """Union extra hits from each query when merged results may miss a relevant chunk."""
    by_chunk: dict[str, RetrievalResult] = {r.chunk_id: r for r in merged}
    for results in per_query_results:
        for result in results[:extra_per_query]:
            existing = by_chunk.get(result.chunk_id)
            if existing is None or result.score > existing.score:
                by_chunk[result.chunk_id] = result
    out = list(by_chunk.values())
    out.sort(key=lambda x: x.score, reverse=True)
    return out
