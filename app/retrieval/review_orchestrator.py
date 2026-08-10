"""Top-level review orchestrator — spec requirements vs. submittal evidence."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from llm.compliance_checker import ComplianceChecker
from llm.requirement_extractor import RequirementExtractor
from models.compliance_verdict import ComplianceVerdict
from models.retrieval_models import RetrievalResult
from models.review_report import ReviewReport
from reporting.citation_verifier import verify_citation
from reporting.consistency_checker import apply_consistency_hints
from reporting.row_builder import RowBuilder
from retrieval.engine import RetrievalEngine
from retrieval.page_context import merge_retrieval_results
from retrieval.query_expander import expand_queries
from retrieval.retrieval_consistency import (
    merge_with_per_query_union,
    query_retrieval_agreement,
)
from retrieval.requirement_dedup import deduplicate_requirements
from retrieval.submittal_context import SubmittalContextPool
from storage.document_file_store import DocumentFileStore
from storage.interfaces import ParentStore
from storage.report_store import ReportStore


class ReviewOrchestrator:

    def __init__(
        self,
        parent_store: ParentStore,
        requirement_extractor: RequirementExtractor,
        compliance_checker: ComplianceChecker,
        retrieval_engine: RetrievalEngine,
        report_store: ReportStore,
        document_file_store: DocumentFileStore | None = None,
    ) -> None:
        self._parent_store = parent_store
        self._extractor = requirement_extractor
        self._checker = compliance_checker
        self._retrieval = retrieval_engine
        self._report_store = report_store
        self._document_file_store = document_file_store
        self._row_builder = RowBuilder(parent_store)

    def run(self, submittal_id: str, spec_document_id: str) -> ReviewReport:
        extracted_requirements = self._load_requirements(spec_document_id)
        requirements = deduplicate_requirements(extracted_requirements)
        req_map = {r.requirement_id: r for r in requirements}

        def _search(query: str, doc_id: str):
            return self._retrieval.search_multi(
                [query],
                document_id=doc_id,
                document_type="SUBMITTAL",
                expand_parent=False,
            )

        context_pool = SubmittalContextPool.build(
            _search, submittal_id, requirements
        )
        verdicts = []

        for requirement in requirements:
            queries = expand_queries(requirement)
            per_query_results = [
                self._retrieval.search(
                    query,
                    document_id=submittal_id,
                    document_type="SUBMITTAL",
                    expand_parent=False,
                )
                for query in queries
            ]
            results = self._retrieval.search_multi(
                queries,
                document_id=submittal_id,
                document_type="SUBMITTAL",
                expand_parent=False,
            )
            agreement = query_retrieval_agreement(per_query_results, top_n=3)
            if agreement < 0.2:
                results = merge_with_per_query_union(results, per_query_results)
            results = context_pool.enrich(results, requirement)
            top_k = 8 if agreement < 0.2 else 6
            context, anchor_page = merge_retrieval_results(results, top_k=top_k)
            retrieval_page, retrieval_snippet = _retrieval_hint(results)

            # Fans out into one verdict per equipment unit (RTU-1, RTU-2, ...)
            # when the submittal's table records show more than one — see
            # ComplianceChecker.check_all_units. A single-unit or
            # unit-less submittal still yields exactly one verdict here,
            # identical to the old behavior.
            unit_verdicts = self._checker.check_all_units(
                requirement=requirement,
                submittal_context=context,
                page=anchor_page,
                submittal_id=submittal_id,
                retrieval_page=retrieval_page,
                retrieval_snippet=retrieval_snippet,
            )

            for i, verdict in enumerate(unit_verdicts):
                if verdict.status == "NEEDS_INFO" and self._should_retry(
                    requirement, context, verdict
                ):
                    broad_results = context_pool.enrich(results, requirement, extra_k=8)
                    broad_context, broad_page = merge_retrieval_results(
                        broad_results,
                        top_k=8,
                    )
                    broad_retrieval_page, broad_snippet = _retrieval_hint(broad_results)
                    if broad_context.strip() and broad_context != context:
                        retry = self._checker.check(
                            requirement=requirement,
                            submittal_context=broad_context,
                            page=broad_page or anchor_page,
                            submittal_id=submittal_id,
                            retrieval_page=broad_retrieval_page or retrieval_page,
                            retrieval_snippet=broad_snippet or retrieval_snippet,
                            equipment_tag=verdict.equipment_tag,
                        )
                        if retry.status != "NEEDS_INFO":
                            unit_verdicts[i] = retry

            verdicts.extend(unit_verdicts)

        for idx, verdict in enumerate(verdicts):
            if verdict.status != "NEEDS_INFO":
                continue
            requirement = req_map.get(verdict.requirement_id)
            if requirement is None:
                continue
            # Only pool in other rows' evidence when it's topically about
            # *this* requirement — otherwise an unrelated row's citation
            # (e.g. a wiring-diagram clearance note) can bleed in and get
            # cited for a completely different ask.
            pooled_context = _pool_evidence_context(verdicts, requirement)
            if not pooled_context:
                continue
            queries = expand_queries(requirement)
            results = self._retrieval.search_multi(
                queries,
                document_id=submittal_id,
                document_type="SUBMITTAL",
                expand_parent=False,
            )
            results = context_pool.enrich(results, requirement)
            context, anchor_page = merge_retrieval_results(results, top_k=8)
            augmented = (
                f"{context}\n\n--- Related evidence from other checks ---\n"
                f"{pooled_context}"
            )
            retrieval_page, retrieval_snippet = _retrieval_hint(results)
            retry = self._checker.check(
                requirement=requirement,
                submittal_context=augmented,
                page=anchor_page,
                submittal_id=submittal_id,
                retrieval_page=retrieval_page,
                retrieval_snippet=retrieval_snippet,
                equipment_tag=verdict.equipment_tag,
            )
            if retry.status != "NEEDS_INFO":
                verdicts[idx] = retry

        verdicts = apply_consistency_hints(requirements, verdicts)
        verdicts = self._verify_citations(submittal_id, verdicts)

        summary = {
            "pass": sum(1 for v in verdicts if v.status == "PASS"),
            "fail": sum(1 for v in verdicts if v.status == "FAIL"),
            "needs_info": sum(1 for v in verdicts if v.status == "NEEDS_INFO"),
            "requires_signoff": sum(
                1 for v in verdicts if "[REQUIRES ENGINEER SIGN-OFF]" in v.reasoning
            ),
            "requirements_extracted": len(extracted_requirements),
            "requirements_reviewed": len(requirements),
        }

        rows = self._row_builder.build(requirements, verdicts)

        report = ReviewReport(
            report_id=str(uuid.uuid4()),
            submittal_id=submittal_id,
            spec_document_id=spec_document_id,
            verdicts=verdicts,
            summary=summary,
            generated_at=datetime.now(timezone.utc),
            rows=rows,
        )
        self._report_store.save(report)
        return report

    def _verify_citations(self, submittal_id: str, verdicts: list) -> list:
        """Downgrade PASS/FAIL rows whose cited quote isn't actually on the cited page.

        Cheap (pure PyMuPDF text extraction, no LLM) so every row is checked,
        not just a sample.
        """
        if self._document_file_store is None:
            return verdicts

        pdf_path = self._document_file_store.get_path(submittal_id)
        if pdf_path is None:
            return verdicts

        verified: list = []
        for verdict in verdicts:
            if verdict.status not in ("PASS", "FAIL"):
                verified.append(verdict)
                continue
            if verify_citation(pdf_path, verdict.evidence_page, verdict.evidence_text):
                verified.append(verdict)
                continue
            verified.append(
                ComplianceVerdict(
                    **{
                        **verdict.__dict__,
                        "status": "NEEDS_INFO",
                        "reasoning": (
                            verdict.reasoning
                            + " [citation could not be verified against source page]"
                        ),
                    }
                )
            )
        return verified

    @staticmethod
    def _should_retry(
        requirement,
        context: str,
        verdict,
    ) -> bool:
        if verdict.reasoning.startswith("No submittal content retrieved"):
            return True
        from retrieval.query_expander import extract_terms

        terms = extract_terms(requirement.requirement_text)
        if requirement.expected_value:
            terms.append(str(requirement.expected_value).lower())
        if not terms:
            return False
        ctx_lower = context.lower()
        hits = sum(1 for t in terms if t in ctx_lower)
        return hits < max(1, len(terms) // 3)

    def _load_requirements(self, spec_document_id: str):
        parents = self._parent_store.list_by_document(spec_document_id)
        requirements = []
        for parent in parents:
            if parent.document_type.upper() != "SPEC":
                continue
            requirements.extend(self._extractor.extract(parent))
        return requirements


def _pool_evidence_context(verdicts: list, requirement) -> str:
    """Other rows' PASS/FAIL evidence, filtered to what's actually on-topic
    for `requirement` — prevents an unrelated row's citation from bleeding
    into this one just because it's sitting in the same review."""
    from llm.evidence_validator import evidence_matches_requirement

    parts: list[str] = []
    seen: set[str] = set()
    for verdict in verdicts:
        if verdict.status not in ("PASS", "FAIL"):
            continue
        text = verdict.evidence_text.strip()
        if not text or text == "No matching submittal evidence found.":
            continue
        if not evidence_matches_requirement(requirement, text):
            continue
        key = text[:80].lower()
        if key in seen:
            continue
        seen.add(key)
        parts.append(text)
    return "\n\n".join(parts[:25])


def _retrieval_hint(results: list[RetrievalResult]) -> tuple[int, str]:
    if not results:
        return 0, ""
    top = results[0]
    snippet = re.sub(r"--- Page \d+ ---\s*", "", top.text).strip()
    if len(snippet) > 400:
        snippet = snippet[:400]
    return top.page_number, snippet
