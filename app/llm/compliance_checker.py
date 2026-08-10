"""Compare submittal content against a single requirement."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from llm.client import LLMClient
from llm.json_utils import parse_json
from llm.numeric_extractor import extract_numeric_match
from llm.structured_field_matcher import find_structured_evidence
from llm.unit_coherence import value_appears_with_unit
from models.compliance_verdict import ComplianceVerdict, VerdictStatus
from models.requirement_item import RequirementItem
from retrieval.config import ComplianceConfig
from retrieval.page_context import (
    best_evidence_from_context,
    filter_context_to_pages,
    page_at_position,
    parse_llm_evidence_page,
    pages_in_context,
)
from llm.evidence_validator import (
    distinctive_terms,
    evidence_matches_requirement,
    extract_manufacturer_evidence,
    presence_evidence_qualifies,
    reconcile_verdict,
    verify_grounding,
    _term_in_text,
    _token_overlap,
)
from storage.table_record_store import TableRecordStore

_OPERATORS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    "==": lambda a, b: a == b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
}

_APPROVED_MANUFACTURERS = ("trane", "carrier", "york")
_MANUFACTURER_TRIGGERS = (
    "manufacturer", "basis of design", "approved", "equal",
    "trane", "carrier", "york",
)


def _coerce_int(value: object, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _coerce_float(value: object, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _coerce_str(value: object, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip()


def _is_submittal_item_requirement(requirement: RequirementItem) -> bool:
    text = requirement.requirement_text.lower()
    if requirement.requirement_type == "procedural":
        return True
    return any(word in text for word in ("submit", "provide", "include", "furnish"))


def _is_descriptive_requirement(requirement: RequirementItem) -> bool:
    """Material/boolean rows with label:value content in the submittal."""
    return requirement.requirement_type in ("material", "boolean")


def _uses_evidence_match(requirement: RequirementItem) -> bool:
    return _is_submittal_item_requirement(requirement) or _is_descriptive_requirement(
        requirement
    )


def _requirement_terms(requirement: RequirementItem) -> list[str]:
    return distinctive_terms(requirement)


def _material_value_mismatch(requirement: RequirementItem, found_value: str) -> bool:
    """True only when a found table value can be confidently said to
    contradict a single, non-alternate expected value.

    Presence-only matching ("is this field on the page at all") is right
    for procedural asks, but a material row with its own expected_value
    (voltage, refrigerant type, compressor type, ...) needs the VALUE
    checked too — otherwise a wrongly-valued field (e.g. 230V instead of
    the required 460V) reads as "found" and silently passes. Never fires
    when the requirement itself states accepted alternates ("X or Y
    accepted"), since a single expected_value string can't represent that
    full set and a strict compare would wrongly fail a valid alternate.
    """
    if not requirement.expected_value or requirement.requirement_type != "material":
        return False
    if " or " in requirement.requirement_text.lower():
        return False
    found = str(found_value).strip().lower()
    expected = str(requirement.expected_value).strip().lower()
    return expected not in found and found not in expected


class ComplianceChecker:

    PROMPT_PATH = Path(__file__).parent / "prompts" / "compliance_check_v1.txt"

    def __init__(
        self,
        llm: LLMClient,
        config: ComplianceConfig,
        table_record_store: TableRecordStore | None = None,
    ) -> None:
        self._llm = llm
        self._config = config
        self._table_record_store = table_record_store

    def _table_records(self, submittal_id: str, context: str) -> list:
        if self._table_record_store is None:
            return []
        pages = pages_in_context(context)
        if not pages:
            return []
        return self._table_record_store.get_by_document_pages(submittal_id, pages)

    def check(
        self,
        requirement: RequirementItem,
        submittal_context: str,
        page: int,
        submittal_id: str,
        retrieval_page: int = 0,
        retrieval_snippet: str = "",
        table_records: list | None = None,
        equipment_tag: str | None = None,
    ) -> ComplianceVerdict:
        """Grade one requirement. `table_records`/`equipment_tag` let a
        caller pre-scope this to a single equipment unit's own records (see
        `check_all_units`) — omit both for the original whole-document
        behavior."""
        verdict = self._check_impl(
            requirement, submittal_context, page, submittal_id,
            retrieval_page, retrieval_snippet, table_records,
        )
        if equipment_tag:
            verdict.equipment_tag = equipment_tag
        return verdict

    def check_all_units(
        self,
        requirement: RequirementItem,
        submittal_context: str,
        page: int,
        submittal_id: str,
        retrieval_page: int = 0,
        retrieval_snippet: str = "",
    ) -> list[ComplianceVerdict]:
        """Like `check`, but when the submittal's structured table records
        span multiple distinct equipment units (RTU-1, RTU-2, RTU-3 — see
        `TableCellRecord.equipment_tag`), grades each unit separately and
        returns one verdict per unit instead of silently collapsing to
        whichever unit's record the matcher happened to pick — the root
        cause of a real per-unit fail getting hidden behind a compliant
        sibling unit. Falls back to a single `check()` call (identical to
        today's behavior) when no multi-unit signal is present.
        """
        if not submittal_context.strip():
            return [
                self.check(
                    requirement, submittal_context, page, submittal_id,
                    retrieval_page, retrieval_snippet,
                )
            ]

        table_records = self._table_records(submittal_id, submittal_context)
        tags = sorted({r.equipment_tag for r in table_records if r.equipment_tag})

        if len(tags) < 2:
            return [
                self.check(
                    requirement, submittal_context, page, submittal_id,
                    retrieval_page, retrieval_snippet, table_records=table_records,
                )
            ]

        verdicts = []
        for tag in tags:
            tag_records = [r for r in table_records if r.equipment_tag == tag]
            unit_pages = {r.page_number for r in tag_records}
            unit_context = filter_context_to_pages(submittal_context, unit_pages)
            verdicts.append(
                self.check(
                    requirement,
                    unit_context or submittal_context,
                    page, submittal_id,
                    retrieval_page, retrieval_snippet,
                    table_records=tag_records,
                    equipment_tag=tag,
                )
            )
        return verdicts

    def _check_impl(
        self,
        requirement: RequirementItem,
        submittal_context: str,
        page: int,
        submittal_id: str,
        retrieval_page: int,
        retrieval_snippet: str,
        table_records: list | None,
    ) -> ComplianceVerdict:
        spec_text = requirement.requirement_text
        spec_page = requirement.spec_page or 0
        anchor_page = retrieval_page or page

        if not submittal_context.strip():
            return self._needs_info_verdict(
                requirement, submittal_id, anchor_page, spec_text, spec_page,
                "No submittal content retrieved for this requirement.",
            )

        if table_records is None:
            table_records = self._table_records(submittal_id, submittal_context)

        deviation = self._manufacturer_deviation_check(
            requirement, submittal_context, submittal_id, anchor_page, spec_text, spec_page
        )
        if deviation is not None:
            return deviation

        if _uses_evidence_match(requirement):
            presence = self._presence_check(
                requirement,
                submittal_context,
                submittal_id,
                anchor_page,
                spec_text,
                spec_page,
                retrieval_snippet,
                table_records,
            )
            if presence is not None:
                return presence

        if (
            self._config.numeric_precheck_enabled
            and requirement.requirement_type == "numeric"
        ):
            numeric = self._numeric_precheck(
                requirement, submittal_context, anchor_page, submittal_id, spec_text, spec_page,
                table_records,
            )
            if numeric is not None:
                return numeric
            # No field-aligned numeric value found by the strict extractor —
            # fall through to the LLM instead of surrendering to NEEDS_INFO.
            # The LLM can read a clean but non-standard-labeled value from
            # context, and its citation still goes through the same
            # grounding/relevance checks below either way.

        return self._llm_check(
            requirement,
            submittal_context,
            anchor_page,
            submittal_id,
            spec_text,
            spec_page,
            retrieval_snippet,
        )

    def _presence_check(
        self,
        requirement: RequirementItem,
        context: str,
        submittal_id: str,
        retrieval_page: int,
        spec_text: str,
        spec_page: int,
        retrieval_snippet: str,
        table_records: list | None = None,
    ) -> ComplianceVerdict | None:
        terms = _requirement_terms(requirement)
        if not terms:
            return None

        if table_records:
            structured = find_structured_evidence(requirement, table_records, None)
            if structured and presence_evidence_qualifies(
                requirement, structured["evidence"]
            ):
                if _material_value_mismatch(requirement, structured["value"]):
                    return ComplianceVerdict(
                        verdict_id=str(uuid.uuid4()),
                        requirement_id=requirement.requirement_id,
                        submittal_id=submittal_id,
                        status="FAIL",
                        confidence=0.9,
                        evidence_text=structured["evidence"],
                        evidence_page=structured["page"] or retrieval_page,
                        reasoning=(
                            f"Field found but value does not match: required "
                            f"'{requirement.expected_value}', submittal states "
                            f"'{structured['value']}'."
                        ),
                        reviewed_at=datetime.now(timezone.utc),
                        submittal_value=structured["evidence"],
                        spec_requirement_text=spec_text,
                        spec_ref_page=spec_page,
                    )
                return ComplianceVerdict(
                    verdict_id=str(uuid.uuid4()),
                    requirement_id=requirement.requirement_id,
                    submittal_id=submittal_id,
                    status="PASS",
                    confidence=0.95,
                    evidence_text=structured["evidence"],
                    evidence_page=structured["page"] or retrieval_page,
                    reasoning=(
                        "Required submittal item found via structured table "
                        "record (row/column mechanically grounded, not inferred)."
                    ),
                    reviewed_at=datetime.now(timezone.utc),
                    submittal_value=structured["evidence"],
                    spec_requirement_text=spec_text,
                    spec_ref_page=spec_page,
                )

        ctx_lower = context.lower()
        hits = sum(1 for term in terms if _term_in_text(term, ctx_lower))
        if hits < max(1, len(terms) // 3):
            return None

        evidence_text, evidence_page = best_evidence_from_context(context, terms)
        if not evidence_text and retrieval_snippet:
            evidence_text = retrieval_snippet[:400]
            evidence_page = retrieval_page
        if not evidence_text:
            return None

        if not presence_evidence_qualifies(requirement, evidence_text):
            lines = [
                ln.strip()
                for ln in context.splitlines()
                if ln.strip() and not ln.strip().startswith("--- Page")
            ]
            scored = sorted(
                lines,
                key=lambda ln: sum(1 for t in terms if _term_in_text(t, ln.lower())),
                reverse=True,
            )
            for candidate in scored[:3]:
                if presence_evidence_qualifies(requirement, candidate):
                    evidence_text = candidate[:400]
                    evidence_page = page_at_position(context, context.find(candidate))
                    break
            else:
                return None

        if evidence_page <= 0:
            evidence_page = retrieval_page
        if evidence_page <= 0 and evidence_text:
            pos = context.find(evidence_text[: min(60, len(evidence_text))])
            if pos >= 0:
                evidence_page = page_at_position(context, pos)

        if _material_value_mismatch(requirement, evidence_text):
            return ComplianceVerdict(
                verdict_id=str(uuid.uuid4()),
                requirement_id=requirement.requirement_id,
                submittal_id=submittal_id,
                status="FAIL",
                confidence=0.75,
                evidence_text=evidence_text,
                evidence_page=evidence_page,
                reasoning=(
                    f"Field found but value does not match: required "
                    f"'{requirement.expected_value}', submittal states "
                    f"'{evidence_text}'."
                ),
                reviewed_at=datetime.now(timezone.utc),
                submittal_value=evidence_text,
                spec_requirement_text=spec_text,
                spec_ref_page=spec_page,
            )

        return ComplianceVerdict(
            verdict_id=str(uuid.uuid4()),
            requirement_id=requirement.requirement_id,
            submittal_id=submittal_id,
            status="PASS",
            confidence=0.92,
            evidence_text=evidence_text,
            evidence_page=evidence_page,
            reasoning="Required submittal item found in retrieved document content.",
            reviewed_at=datetime.now(timezone.utc),
            submittal_value=evidence_text,
            spec_requirement_text=spec_text,
            spec_ref_page=spec_page,
        )

    def _numeric_precheck(
        self,
        requirement: RequirementItem,
        context: str,
        page: int,
        submittal_id: str,
        spec_text: str,
        spec_page: int,
        table_records: list | None = None,
    ) -> ComplianceVerdict | None:
        if not requirement.expected_value or not requirement.comparison_operator:
            return None

        try:
            expected = float(requirement.expected_value)
        except ValueError:
            return None

        found = extract_numeric_match(requirement, context, table_records)
        if found is None:
            return None

        if not value_appears_with_unit(
            found["value"], requirement.unit, found["evidence"]
        ):
            return None

        op = _OPERATORS.get(requirement.comparison_operator)
        if op is None:
            return None

        passed = op(found["value"], expected)
        unit_label = requirement.unit or ""
        evidence_page = found["page"] or page
        reasoning = (
            f"Field-aligned check: found {found['value']} {unit_label}, "
            f"required {requirement.comparison_operator} {expected} {unit_label}."
        )
        return ComplianceVerdict(
            verdict_id=str(uuid.uuid4()),
            requirement_id=requirement.requirement_id,
            submittal_id=submittal_id,
            status="PASS" if passed else "FAIL",
            confidence=0.98,
            evidence_text=found["evidence"],
            evidence_page=evidence_page,
            reasoning=reasoning,
            reviewed_at=datetime.now(timezone.utc),
            submittal_value=f"{found['value']} {unit_label}".strip(),
            spec_requirement_text=spec_text,
            spec_ref_page=spec_page,
        )

    def _llm_check(
        self,
        requirement: RequirementItem,
        context: str,
        page: int,
        submittal_id: str,
        spec_text: str,
        spec_page: int,
        retrieval_snippet: str = "",
    ) -> ComplianceVerdict:
        prompt = self._render_prompt(requirement, context, page)
        raw = self._llm.complete(
            prompt,
            model=self._config.compliance_check_model,
        )
        data = parse_json(raw)

        status: VerdictStatus = data.get("status") or "NEEDS_INFO"
        if status not in ("PASS", "FAIL", "NEEDS_INFO"):
            status = "NEEDS_INFO"
        confidence = _coerce_float(data.get("confidence"))
        evidence_text = _coerce_str(data.get("evidence_text"))
        terms = _requirement_terms(requirement)

        grounded, _grounding_reason = verify_grounding(requirement, evidence_text, context)
        if not grounded:
            fallback_text, fallback_page = best_evidence_from_context(context, terms)
            if not fallback_text and retrieval_snippet:
                fallback_text = retrieval_snippet[:400]
                fallback_page = page
            if fallback_text and status in ("PASS", "FAIL"):
                evidence_text = fallback_text
                evidence_page = fallback_page or page
            elif fallback_text and _token_overlap(evidence_text, context) >= 0.2:
                evidence_text = fallback_text
                evidence_page = fallback_page or page
            else:
                evidence_page = page
                if not evidence_text or evidence_text == "No matching submittal evidence found.":
                    return self._needs_info_verdict(
                        requirement, submittal_id, evidence_page, spec_text, spec_page,
                        "LLM returned no evidence citation.",
                    )
                return self._needs_info_verdict(
                    requirement, submittal_id, evidence_page, spec_text, spec_page,
                    "Evidence not grounded in retrieved submittal context — widen retrieval or review manually.",
                )
        else:
            evidence_page = parse_llm_evidence_page(context, evidence_text, page)

        if not evidence_text or evidence_text == "No matching submittal evidence found.":
            return self._needs_info_verdict(
                requirement, submittal_id, evidence_page, spec_text, spec_page,
                "LLM returned no evidence citation.",
            )

        if evidence_page <= 0:
            evidence_page = page

        if confidence < self._config.llm_confidence_threshold:
            if self._evidence_supports_verdict(requirement, evidence_text, status):
                data["reasoning"] = (
                    f"{_coerce_str(data.get('reasoning'))} "
                    f"(low confidence {confidence:.2f}; manual review suggested.)"
                ).strip()
            else:
                status = "NEEDS_INFO"
                data["reasoning"] = (
                    f"{_coerce_str(data.get('reasoning'))} "
                    f"(confidence {confidence:.2f} below threshold "
                    f"{self._config.llm_confidence_threshold})."
                ).strip()

        reasoning = _coerce_str(data.get("reasoning"))
        if status in ("PASS", "FAIL"):
            if not evidence_matches_requirement(requirement, evidence_text):
                better, better_page = best_evidence_from_context(context, terms)
                if better and evidence_matches_requirement(requirement, better):
                    evidence_text = better
                    if better_page > 0:
                        evidence_page = better_page
                else:
                    # A FAIL grounded in evidence for the wrong field (e.g. a
                    # filter's MERV rating cited against a compressor-type
                    # requirement) is exactly as wrong as a PASS would be —
                    # both need the same downgrade, not just PASS.
                    status = "NEEDS_INFO"
                    reasoning = (
                        "Citation does not contain requirement-specific terms; "
                        "re-retrieval or manual review needed."
                    )

        still_grounded, _ = verify_grounding(requirement, evidence_text, context)
        if status in ("PASS", "FAIL") and not still_grounded:
            status = "NEEDS_INFO"
            reasoning = "Quote not grounded in retrieved context."

        status, reasoning = reconcile_verdict(
            requirement, status, evidence_text, reasoning, context=context
        )

        return ComplianceVerdict(
            verdict_id=str(uuid.uuid4()),
            requirement_id=requirement.requirement_id,
            submittal_id=submittal_id,
            status=status,
            confidence=confidence,
            evidence_text=evidence_text,
            evidence_page=evidence_page,
            reasoning=reasoning,
            reviewed_at=datetime.now(timezone.utc),
            submittal_value=_coerce_str(data.get("submittal_value")) or evidence_text,
            spec_requirement_text=spec_text,
            spec_ref_page=spec_page,
        )

    @staticmethod
    def _evidence_supports_verdict(
        requirement: RequirementItem,
        evidence_text: str,
        status: VerdictStatus,
    ) -> bool:
        if len(evidence_text) < 15:
            return False
        lower = evidence_text.lower()
        req_lower = requirement.requirement_text.lower()

        if requirement.requirement_type == "numeric" and requirement.expected_value:
            if requirement.expected_value in evidence_text:
                return True
            if requirement.unit and requirement.unit.lower() in lower:
                return True

        keywords = [w for w in req_lower.split() if len(w) > 4]
        if keywords and sum(1 for w in keywords if w in lower) >= max(1, len(keywords) // 3):
            return status in ("PASS", "FAIL")
        return False

    def _manufacturer_deviation_check(
        self,
        requirement: RequirementItem,
        context: str,
        submittal_id: str,
        page: int,
        spec_text: str,
        spec_page: int,
    ) -> ComplianceVerdict | None:
        req_lower = requirement.requirement_text.lower()
        if not any(t in req_lower for t in _MANUFACTURER_TRIGGERS):
            return None

        spec_approved = [m for m in _APPROVED_MANUFACTURERS if m in req_lower]
        if not spec_approved:
            return None

        ctx_lower = context.lower()
        if any(m in ctx_lower for m in spec_approved):
            return None

        submittal_mfr, mfr_evidence, mfr_page = extract_manufacturer_evidence(context)
        if not submittal_mfr:
            return None

        if any(m in submittal_mfr.lower() for m in spec_approved):
            return None

        if mfr_page <= 0:
            mfr_page = 1 if "--- Page 1 ---" in context else page

        evidence_line = mfr_evidence or submittal_mfr

        return ComplianceVerdict(
            verdict_id=str(uuid.uuid4()),
            requirement_id=requirement.requirement_id,
            submittal_id=submittal_id,
            status="FAIL",
            confidence=0.85,
            evidence_text=evidence_line,
            evidence_page=mfr_page,
            reasoning=(
                "[REQUIRES ENGINEER SIGN-OFF] "
                f"Submittal manufacturer '{submittal_mfr}' differs from spec "
                f"basis-of-design ({', '.join(m.title() for m in spec_approved)}). "
                "No equal approval documentation found."
            ),
            reviewed_at=datetime.now(timezone.utc),
            submittal_value=submittal_mfr,
            spec_requirement_text=spec_text,
            spec_ref_page=spec_page,
        )

    def _render_prompt(
        self,
        requirement: RequirementItem,
        context: str,
        page: int,
    ) -> str:
        template = self.PROMPT_PATH.read_text(encoding="utf-8")
        return (
            template.replace("{{ requirement_text }}", requirement.requirement_text)
            .replace("{{ requirement_type }}", requirement.requirement_type)
            .replace("{{ expected_value }}", requirement.expected_value or "N/A")
            .replace("{{ unit }}", requirement.unit or "")
            .replace("{{ comparison_operator }}", requirement.comparison_operator or "N/A")
            .replace("{{ submittal_context }}", context)
            .replace("{{ page }}", str(page))
        )

    def _needs_info_verdict(
        self,
        requirement: RequirementItem,
        submittal_id: str,
        page: int,
        spec_text: str,
        spec_page: int,
        reasoning: str,
    ) -> ComplianceVerdict:
        return ComplianceVerdict(
            verdict_id=str(uuid.uuid4()),
            requirement_id=requirement.requirement_id,
            submittal_id=submittal_id,
            status="NEEDS_INFO",
            confidence=0.0,
            evidence_text="No matching submittal evidence found.",
            evidence_page=page,
            reasoning=reasoning,
            reviewed_at=datetime.now(timezone.utc),
            submittal_value="",
            spec_requirement_text=spec_text,
            spec_ref_page=spec_page,
        )
