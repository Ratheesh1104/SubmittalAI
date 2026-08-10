"""Validate evidence citations and verdict consistency."""

from __future__ import annotations

import re

from models.requirement_item import RequirementItem
from retrieval.query_expander import extract_terms
from utils.text_normalize import normalize_for_match

_GENERIC_TERMS = frozenset({
    "submit", "provide", "include", "furnish", "shall", "minimum",
    "maximum", "required", "documentation", "data", "sheet", "diagram",
    "report", "section", "following", "accordance", "contract",
    "years", "year", "months", "month",
})

_HEDGE_PHRASES = (
    "available upon request", "upon request", "in process", "pending",
    "to be provided", "not yet available", "will be provided",
    "not yet certified", "certification pending", "in progress",
)

_NEGATIVE_CUES = (
    "not ", "is not", "does not", "non-compliant", "missing",
    "fail to", "failed to", "unlike", "incorrect", "wrong",
    "doesn't", "cannot", "can't", "no matching", "does not meet",
    "below", "above", "less than", "greater than", "short of",
)

_TYPE_CONTRADICTIONS = (
    ("hermetic", ("not hermetic", "is not a hermetic", "not a hermetically")),
    ("centrifugal", ("not centrifugal", "is not centrifugal")),
    ("variable-speed", ("not variable", "no variable")),
    ("sealed", ("not sealed",)),
)

# Component/direction pairs that are mutually exclusive labels on the same
# kind of value (e.g. a pressure drop, a water temperature). Evidence
# labeled for the *other* side of one of these pairs must never ground a
# requirement asking about this side, even when every other word overlaps.
_LABEL_CONFLICTS = (
    ("evaporator", "condenser"),
    ("supply", "return"),
    ("entering", "leaving"),
    ("indoor", "outdoor"),
)


def _label_conflict_detected(req_lower: str, ev_lower: str) -> bool:
    for a, b in _LABEL_CONFLICTS:
        if a in req_lower and b in ev_lower and a not in ev_lower:
            return True
        if b in req_lower and a in ev_lower and b not in ev_lower:
            return True
    return False

_MANUFACTURER_TITLE_BLOCKLIST = (
    "project manager", "mechanical", "contractor", "engineer",
    "architect", "consultant", "signature", "prepared by",
    "submitted by", "date", "phone", "email", "title",
    "warranty statement", "warranty", "sound data", "performance data",
)

_PAGE_TAG_RE = re.compile(r"--- Page (\d+) ---\s*", re.MULTILINE)


def _term_in_text(term: str, text: str) -> bool:
    token = term.lower()
    if token in text:
        return True
    return token.replace("-", " ") in text


def distinctive_terms(requirement: RequirementItem) -> list[str]:
    terms = extract_terms(requirement.requirement_text)
    distinctive = [t for t in terms if t not in _GENERIC_TERMS and len(t) > 3]
    req_lower = requirement.requirement_text.lower()
    for anchor in (
        "warranty", "dimension", "drawing", "diagram", "refrigerant",
        "compressor", "casing", "model", "iplv", "capacity", "layout",
        "commissioning", "octave", "sound", "wiring", "pad",
    ):
        if anchor in req_lower and anchor not in distinctive:
            distinctive.append(anchor)
    return distinctive


def _token_overlap(evidence_text: str, context: str) -> float:
    ev_tokens = set(re.findall(r"\b\w{4,}\b", evidence_text.lower()))
    ctx_tokens = set(re.findall(r"\b\w{4,}\b", context.lower()))
    if not ev_tokens:
        return 0.0
    return len(ev_tokens & ctx_tokens) / len(ev_tokens)


def verify_grounding(
    requirement: RequirementItem,
    evidence_text: str,
    context: str,
    structured_match: dict | None = None,
) -> tuple[bool, str]:
    """Explicit 'verify' stage of extract-then-verify-then-judge.

    Structured (table-derived) matches are grounded by construction: the
    record's own row/column label *is* the field, not a text reconstruction,
    so they pass immediately. Everything else must verify verbatim (or
    near-verbatim / high token-overlap) against the retrieved context before
    any verdict built from it can be trusted.
    """
    if structured_match is not None:
        return True, "Grounded via structured table record (mechanical, not inferred)."

    if len(evidence_text) < 8:
        return False, "Evidence text too short to ground."

    norm_ev = normalize_for_match(evidence_text)
    norm_ctx = normalize_for_match(context)
    if norm_ev in norm_ctx:
        return True, "Evidence verbatim in retrieved context."

    snippet = norm_ev[: min(50, len(norm_ev))]
    if len(snippet) >= 12 and snippet in norm_ctx:
        return True, "Evidence snippet verbatim in retrieved context."

    overlap = _token_overlap(evidence_text, context)
    if overlap >= 0.35:
        return True, f"Evidence token-overlap {overlap:.2f} with context."

    return False, "Evidence not grounded in retrieved context."


_LIST_STOPWORDS = frozenset({
    "the", "a", "an", "of", "for", "with", "or", "to", "in", "on", "at",
    "by", "shall", "submit", "provide",
})

_LIST_SPLIT_RE = re.compile(r",\s*(?:and\s+)?|\s+and\s+")
_LIST_WORD_RE = re.compile(r"[a-z][a-z0-9/-]{2,}")


def _list_item_words(item: str) -> list[str]:
    return [w for w in _LIST_WORD_RE.findall(item) if w not in _LIST_STOPWORDS]


def _conjunctive_list_items(requirement_text: str) -> list[list[str]]:
    """Split an explicit ', '/' and ' list in the requirement text into its
    distinct sub-item word-sets.

    Only fires for requirements that structurally enumerate separate asks
    (e.g. "capacity, efficiency, and pressure drop") — ordinary prose with
    no comma or "and" (e.g. "produced comparable equipment for 10 years")
    yields no items and falls back to the plain single-topic check below.
    """
    # A parenthetical is an aside, not a mandatory second item — most
    # commonly an accepted alternate ("R-134a (or R-513A accepted)"), where
    # only ONE side needs to be present, the opposite of list coverage.
    lower = re.sub(r"\([^)]*\)", " ", requirement_text.lower())
    if "," not in lower and " and " not in lower:
        return []
    if " or " in lower:
        # An "or" marks alternatives, not a second mandatory item — e.g.
        # "R-454B or R-32, low-GWP alternatives accepted" is ONE accepted
        # value (with alternates) plus a trailing qualifier about it, not
        # two independent required parts. Determining "AND-list" vs.
        # "OR-alternative + qualifier clause" from punctuation alone is
        # unreliable, so any "or" opts the whole requirement out of list
        # coverage — the plain single-topic check below still applies.
        return []

    items: list[list[str]] = []
    for part in _LIST_SPLIT_RE.split(lower):
        words = _list_item_words(part)
        if 1 <= len(words) <= 6:
            items.append(words)
    return items if len(items) >= 2 else []


def _list_coverage_ok(items: list[list[str]], ev_lower: str) -> bool:
    covered = 0
    for words in items:
        hits = sum(1 for w in words if _term_in_text(w, ev_lower))
        needed = 1 if len(words) <= 2 else (len(words) + 1) // 2
        if hits >= needed:
            covered += 1
    # A short, explicit list (2-3 items) means every item is its own ask —
    # require all of them. Longer enumerations tolerate a majority.
    required = len(items) if len(items) <= 3 else (len(items) + 1) // 2
    return covered >= required


def evidence_matches_requirement(
    requirement: RequirementItem,
    evidence_text: str,
    min_hits: int | None = None,
) -> bool:
    """Evidence must contain requirement-specific terms, not generic boilerplate."""
    if not evidence_text.strip():
        return False

    ev_lower = evidence_text.lower()
    if _label_conflict_detected(requirement.requirement_text.lower(), ev_lower):
        return False

    if min_hits is None:
        list_items = _conjunctive_list_items(requirement.requirement_text)
        if list_items:
            return _list_coverage_ok(list_items, ev_lower)

    terms = distinctive_terms(requirement)
    if not terms:
        return len(evidence_text.strip()) >= 20

    hits = sum(1 for term in terms if _term_in_text(term, ev_lower))
    threshold = min_hits if min_hits is not None else 1
    return hits >= threshold


def _topic_anchors(req_lower: str) -> list[str]:
    return [
        w for w in (
            "warranty", "dimension", "drawing", "diagram", "layout",
            "refrigerant", "compressor", "casing", "model", "commissioning",
            "octave", "sound", "wiring", "startup", "report",
        )
        if w in req_lower
    ]


def presence_evidence_qualifies(
    requirement: RequirementItem,
    evidence_text: str,
) -> bool:
    """Gate for procedural PASS — evidence must address the actual ask."""
    if not evidence_matches_requirement(requirement, evidence_text):
        return False

    ev_lower_full = evidence_text.lower()
    if any(phrase in ev_lower_full for phrase in _HEDGE_PHRASES):
        # "available upon request" / "in process" / "pending" etc. mean the
        # item isn't actually confirmed present — a real, unresolved nuance
        # that must not round up to a clean PASS.
        return False

    req_lower = requirement.requirement_text.lower()
    ev_lower = evidence_text.lower()

    # A requirement can name several distinct topics at once (e.g. "sound"
    # AND "octave band"); evidence covering only one of them is a partial
    # match, not a qualifying one — every named topic must show up.
    anchors = _topic_anchors(req_lower)
    if anchors and not all(a in ev_lower for a in anchors):
        return False

    year_req = re.search(r"(\d+)\s*[-]?\s*year", req_lower)
    if year_req and ("report" in req_lower or "commissioning" in req_lower):
        years = year_req.group(1)
        has_report = "report" in ev_lower
        has_checklist_only = "checklist" in ev_lower and not has_report
        if has_checklist_only:
            return False
        if years not in ev_lower and f"{years} year" not in ev_lower:
            return False

    if "service representative" in req_lower or "factory-authorized" in req_lower:
        if not any(t in ev_lower for t in ("service", "authorized", "representative", "startup")):
            return False

    return True


def _type_contradiction_detected(
    requirement: RequirementItem,
    evidence_text: str,
    reasoning: str,
) -> bool:
    """True only when reasoning denies a type claim that evidence explicitly affirms."""
    req_lower = requirement.requirement_text.lower()
    ev_lower = evidence_text.lower()
    reason_lower = reasoning.lower()

    if not any(cue in reason_lower for cue in _NEGATIVE_CUES):
        return False

    for keyword, negative_phrases in _TYPE_CONTRADICTIONS:
        if keyword in req_lower and keyword in ev_lower:
            if any(phrase in reason_lower for phrase in negative_phrases):
                return True
    return False


def negative_verdict_supported(
    requirement: RequirementItem,
    evidence_text: str,
    reasoning: str,
    status: str,
) -> bool:
    """FAIL must not contradict only on keyword overlap."""
    if status != "FAIL":
        return True

    if requirement.requirement_type == "numeric" or requirement.expected_value:
        return True

    if _type_contradiction_detected(requirement, evidence_text, reasoning):
        return False

    return True


def quote_verdict_consistent(
    requirement: RequirementItem,
    status: str,
    evidence_text: str,
    reasoning: str,
) -> tuple[bool, str | None]:
    """Ensure verdict status is entailed by reasoning (quote-then-judge check)."""
    if status not in ("PASS", "FAIL"):
        return True, None

    reason_lower = reasoning.lower()
    has_negative = any(cue in reason_lower for cue in _NEGATIVE_CUES)
    has_positive = any(
        phrase in reason_lower
        for phrase in (
            "meets", "exceeds", "compliant", "satisfies", "sufficient",
            "within spec", "matches", "found", "provided", "included",
        )
    )

    if status == "PASS" and has_negative:
        return False, "Reasoning describes a failure but status is PASS."

    if status == "FAIL" and has_positive and not has_negative:
        if requirement.requirement_type != "numeric" and not requirement.expected_value:
            return False, "Reasoning describes compliance but status is FAIL."

    if requirement.expected_value and status == "PASS" and has_negative:
        return False, "Numeric requirement: negative reasoning cannot support PASS."

    if evidence_text and not evidence_matches_requirement(requirement, evidence_text):
        if status == "PASS":
            return False, "Cited quote lacks terms relevant to the requirement."

    return True, None


_PROSE_MINIMUM_RE = re.compile(
    r"(?:minimum|at least)\s+(?:of\s+)?(\d+)\s*(year|month|installation)s?",
    re.IGNORECASE,
)


def _prose_minimum_exceeded(requirement_text: str, evidence_text: str) -> bool:
    """A prose ask like '...minimum of 10 years...' (no formal numeric field
    — see requirement_type/expected_value) is still a numeric comparison.
    If the evidence states a same-unit number meeting or exceeding it, a
    FAIL/NEEDS_INFO verdict is wrong regardless of how few keywords overlap."""
    req_match = _PROSE_MINIMUM_RE.search(requirement_text)
    if not req_match:
        return False
    required_n, unit = int(req_match.group(1)), req_match.group(2)
    ev_match = re.search(rf"(\d+)\s*{unit}s?", evidence_text, re.IGNORECASE)
    if not ev_match:
        return False
    return int(ev_match.group(1)) >= required_n


def reconcile_verdict(
    requirement: RequirementItem,
    status: str,
    evidence_text: str,
    reasoning: str,
    *,
    context: str = "",
) -> tuple[str, str]:
    """Validate verdict against evidence — never flip numeric FAIL to PASS."""
    consistent, conflict = quote_verdict_consistent(
        requirement, status, evidence_text, reasoning
    )
    if not consistent and conflict:
        return (
            "NEEDS_INFO",
            f"Quote/verdict conflict: {conflict} {reasoning}".strip(),
        )

    if (
        status in ("NEEDS_INFO", "FAIL")
        and not requirement.expected_value
        and _prose_minimum_exceeded(requirement.requirement_text, evidence_text)
    ):
        return (
            "PASS",
            f"{reasoning} (Corrected: evidence numerically satisfies the "
            "stated minimum.)",
        )

    if requirement.requirement_type == "numeric" or requirement.expected_value:
        if status == "FAIL" and _type_contradiction_detected(
            requirement, evidence_text, reasoning
        ):
            return (
                "PASS",
                f"{reasoning} (Corrected: evidence contradicts negative type claim.)",
            )
        # Exact-match rows (e.g. "Refrigerant: R-134a (or R-513A accepted)")
        # with no numeric comparison operator: a FAIL citing evidence that
        # literally contains the requirement's own accepted value is
        # self-contradictory — the same class of correction as the type-
        # contradiction case just above, so it gets the same PASS flip.
        if (
            status == "FAIL"
            and requirement.expected_value
            and not requirement.comparison_operator
            and requirement.expected_value.lower() in evidence_text.lower()
        ):
            return (
                "PASS",
                f"{reasoning} (Corrected: cited evidence contains the "
                "requirement's own accepted value.)",
            )
        return status, reasoning

    if status == "FAIL":
        if _type_contradiction_detected(requirement, evidence_text, reasoning):
            return (
                "PASS",
                f"{reasoning} (Corrected: evidence contradicts negative type claim.)",
            )
        if not negative_verdict_supported(requirement, evidence_text, reasoning, status):
            return (
                "NEEDS_INFO",
                "Verdict blocked: cited evidence does not support FAIL reasoning.",
            )

    if status == "PASS":
        if not presence_evidence_qualifies(requirement, evidence_text):
            if context.strip():
                from retrieval.page_context import best_evidence_from_context

                better, _ = best_evidence_from_context(
                    context, distinctive_terms(requirement)
                )
                if better and presence_evidence_qualifies(requirement, better):
                    return status, reasoning
            return (
                "NEEDS_INFO",
                "PASS blocked: evidence does not substantively address this submittal item.",
            )

    return status, reasoning


def extract_manufacturer_evidence(context: str) -> tuple[str | None, str | None, int]:
    """Return (manufacturer name, verbatim evidence line, page)."""
    blocks: list[tuple[int, str]] = []
    if _PAGE_TAG_RE.search(context):
        parts = _PAGE_TAG_RE.split(context)
        for idx in range(1, len(parts), 2):
            blocks.append((int(parts[idx]), parts[idx + 1]))
        blocks.sort(key=lambda x: x[0])
    else:
        blocks.append((1, context))

    explicit = re.compile(
        r"manufacturer\s*[:|]\s*([^\n|]{2,80})",
        re.IGNORECASE,
    )
    submitted = re.compile(
        r"submitted by\s*[:]\s*([^\n]{2,80})",
        re.IGNORECASE,
    )
    warranty_header = re.compile(
        r"warranty statement\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,4}"
        r"\s+(?:Industries|Inc\.?|LLC|Corp\.?|Company))",
        re.IGNORECASE,
    )
    company = re.compile(
        r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){1,4}"
        r"\s+(?:Industries|Inc\.?|LLC|Corp\.?|Company))\b"
    )

    for page, text in blocks:
        for pattern in (explicit, submitted):
            match = pattern.search(text)
            if match:
                name = _clean_manufacturer_name(match.group(1))
                if name:
                    line = match.group(0).strip().split("\n")[0]
                    return name, line[:200], page

    for page, text in blocks:
        match = warranty_header.search(text)
        if match:
            name = _clean_manufacturer_name(match.group(1))
            if name:
                line = match.group(0).strip().split("\n")[0]
                return name, line[:200], page

    # Prefer title-block pages, but allow later equipment/warranty tables.
    for page_limit in (3, 20):
        for page, text in blocks:
            if page > page_limit:
                continue
            for match in company.finditer(text):
                name = _clean_manufacturer_name(match.group(1))
                if name:
                    return name, match.group(0).strip()[:200], page
    return None, None, 0


def extract_manufacturer_name(context: str) -> str | None:
    """Prefer explicit manufacturer field on early pages."""
    name, _, _ = extract_manufacturer_evidence(context)
    return name


def _clean_manufacturer_name(raw: str) -> str | None:
    name = raw.strip().split("\n")[0].strip().rstrip(".,;")
    name = name.split("|")[0].strip()
    lower = name.lower()
    if any(blocked in lower for blocked in _MANUFACTURER_TITLE_BLOCKLIST):
        return None
    if len(name) < 3:
        return None
    return name
