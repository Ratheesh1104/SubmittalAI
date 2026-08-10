"""Page-tagged submittal context helpers."""

from __future__ import annotations

import re

from models.retrieval_models import RetrievalResult

_PAGE_TAG_RE = re.compile(r"--- Page (\d+) ---", re.MULTILINE)


def tag_page(page: int, text: str) -> str:
    return f"--- Page {page} ---\n{text.strip()}"


def merge_retrieval_results(
    results: list[RetrievalResult],
    top_k: int = 3,
) -> tuple[str, int]:
    """Merge top hits into page-tagged context. Returns (context, anchor_page)."""
    if not results:
        return "", 0

    seen: set[tuple[int, str]] = set()
    parts: list[str] = []
    anchor_page = results[0].page_number

    for result in results[:top_k]:
        key = (result.page_number, result.chunk_id)
        if key in seen:
            continue
        seen.add(key)
        text = result.text.strip()
        if _PAGE_TAG_RE.search(text):
            parts.append(text)
        else:
            parts.append(tag_page(result.page_number, text))

    return "\n\n".join(parts), anchor_page


def pages_in_context(context: str) -> list[int]:
    """Return the distinct real PDF page numbers present in tagged context."""
    return sorted({int(m.group(1)) for m in _PAGE_TAG_RE.finditer(context)})


def filter_context_to_pages(context: str, pages: set[int]) -> str:
    """Keep only the page-tagged blocks whose page number is in `pages`.

    Used to scope a multi-equipment submittal's flattened context down to
    one unit's own pages before a text-fallback extractor runs on it — the
    structured table-record path is already unit-scoped by equipment_tag,
    but flattened-text regex fallback has no such boundary on its own.
    """
    if not pages:
        return context
    parts = _PAGE_TAG_RE.split(context)
    if len(parts) < 3:
        return context
    kept: list[str] = []
    for idx in range(1, len(parts), 2):
        page_num = int(parts[idx])
        if page_num in pages:
            kept.append(tag_page(page_num, parts[idx + 1]))
    return "\n\n".join(kept)


def page_at_position(context: str, position: int) -> int:
    """Return the page tag active at a character offset in tagged context."""
    page = 0
    for match in _PAGE_TAG_RE.finditer(context):
        if match.start() <= position:
            page = int(match.group(1))
        else:
            break
    return page


def parse_llm_evidence_page(context: str, evidence_text: str, fallback: int) -> int:
    """Resolve evidence page from ingestion-derived page tags only.

    Never trusts a page number embedded in the LLM's own evidence text — that
    is an unverified LLM claim, not ingestion metadata, and is exactly the
    "guessed after the fact" citation failure this resolves.
    """
    if not evidence_text:
        return fallback

    pos = context.find(evidence_text[: min(80, len(evidence_text))])
    if pos >= 0:
        resolved = page_at_position(context, pos)
        if resolved > 0:
            return resolved

    return fallback


def best_evidence_from_context(
    context: str,
    terms: list[str],
) -> tuple[str, int]:
    """Return best-matching verbatim snippet and its page from tagged context."""
    if not context.strip() or not terms:
        return "", 0

    best_score = 0
    best_text = ""
    best_page = 0

    if _PAGE_TAG_RE.search(context):
        parts = re.split(r"--- Page (\d+) ---\s*", context)
        for idx in range(1, len(parts), 2):
            page = int(parts[idx])
            text = parts[idx + 1]
            line_text, line_score = _pick_evidence_line(text, terms)
            if line_score > best_score:
                best_score = line_score
                best_page = page
                best_text = line_text
    else:
        line_text, line_score = _pick_evidence_line(context, terms)
        if line_score > 0:
            best_text = line_text
            best_page = page_at_position(context, 0)

    return best_text, best_page


def _term_hits(term: str, lower_text: str) -> bool:
    token = term.lower()
    if token in lower_text:
        return True
    return token.replace("-", " ") in lower_text


def _line_conflict_penalty(lower: str, terms: list[str]) -> float:
    """Penalize lines that mix unrelated boilerplate with the requirement topic."""
    penalty = 0.0
    term_set = {t.lower() for t in terms}
    if term_set & {"wiring", "diagram", "drawings"}:
        if "service clearance" in lower or "tube pull" in lower:
            penalty += 4.0
    if "casing" in term_set or "carbon" in term_set:
        if "service clearance" in lower:
            penalty += 2.0
    return penalty


def _pick_evidence_line(text: str, terms: list[str]) -> tuple[str, int]:
    """Pick the most relevant line(s) from chunk text; return (snippet, score)."""
    lines: list[str] = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if len(ln) > 220:
            lines.extend(part.strip() for part in re.split(r"(?<=[.!?])\s+", ln) if part.strip())
        else:
            lines.append(ln)
    if not lines:
        snippet = text.strip()
        return (snippet[:400] if len(snippet) > 400 else snippet), 0

    best_line = ""
    best_score = 0
    for line in lines:
        lower = line.lower()
        score = sum(1 for term in terms if _term_hits(term, lower))
        score -= _line_conflict_penalty(lower, terms)
        if score > best_score:
            best_score = score
            best_line = line

    if best_score > 0:
        return best_line[:400], int(best_score)

    return "", 0
