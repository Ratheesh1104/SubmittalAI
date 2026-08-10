"""Run the real ingestion + retrieval + per-unit grading pipeline against the
100+ page synthetic multi-equipment stress test, score against ground truth.

Uses MockLLMClient — this isolates retrieval, table extraction, and grading
LOGIC accuracy (exactly what today's fixes targeted) from live-model
reasoning quality, which was already separately verified in an earlier
session against the real NVIDIA model. Real embeddings/reranker are used
(slow — several minutes).

Usage: python scripts/run_stress_test.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from api.deps import build_app_context
from llm.config import load_llm_config
from llm.mock_client import MockLLMClient
from models.requirement_item import RequirementItem
from retrieval.page_context import merge_retrieval_results
from retrieval.query_expander import expand_queries
from retrieval.submittal_context import SubmittalContextPool

ROOT = Path(__file__).resolve().parents[1]
SPEC_PDF = ROOT / "data" / "stress_spec.pdf"
SUBMITTAL_PDF = ROOT / "data" / "stress_submittal.pdf"
GROUND_TRUTH_PATH = ROOT / "data" / "stress_ground_truth.json"

# (requirement_id, applicable equipment-tag prefixes, requirement_text,
#  requirement_type, expected_value, comparison_operator, unit, ground-truth field)
REQUIREMENTS = [
    ("rtu_seer2", ("RTU",), "Rooftop units (RTU) shall have SEER2 minimum 15.0.",
     "numeric", "15.0", ">=", None, "seer2_min"),
    ("rtu_refrigerant", ("RTU",), "Refrigerant shall be R-454B or R-32, low-GWP alternatives accepted.",
     "material", "R-454B", None, None, "refrigerant"),
    ("rtu_sound", ("RTU",), "Sound power for rooftop units shall not exceed 78 dBA.",
     "numeric", "78", "<=", "dBA", "sound_max"),
    ("rtu_compressor", ("RTU",), "Compressor construction shall be scroll type.",
     "material", "Scroll", None, None, "compressor_type"),
    ("rtu_economizer", ("RTU",), "Economizer shall be factory-installed.",
     "procedural", None, None, None, "economizer"),
    ("rtu_warranty", ("RTU",), "Minimum compressor warranty shall be 5 years for packaged units.",
     "numeric", "5", ">=", "years", "warranty_min"),
    ("ch_sound", ("CH",), "Chiller sound power shall not exceed 88 dBA.",
     "numeric", "88", "<=", "dBA", "sound_max"),
    ("ch_refrigerant", ("CH",), "Chiller refrigerant shall be R-134a.",
     "material", "R-134a", None, None, "refrigerant"),
    ("ch_compressor", ("CH",), "Chiller compressor construction shall be hermetic type.",
     "material", "Hermetic", None, None, "compressor_type"),
    ("ch_warranty", ("CH",), "Minimum compressor warranty shall be 2 years for chillers.",
     "numeric", "2", ">=", "years", "warranty_min"),
    ("merv", ("RTU", "AHU"), "Filter media (MERV) shall be minimum MERV 13.",
     "numeric", "13", ">=", "MERV", "merv_min"),
    ("voltage", ("RTU", "CH", "AHU"), "Electrical service shall be 460V/3-Phase/60Hz.",
     "material", "460V/3-Phase/60Hz", None, None, "voltage"),
    ("clearance", ("RTU", "CH", "AHU"), "Minimum service clearance shall be 36 in. on all sides.",
     "numeric", "36", ">=", "in", "clearance_min"),
    ("ahri", ("RTU", "CH", "AHU"), "AHRI certified performance data required for all equipment.",
     "procedural", None, None, None, "ahri_certified"),
    ("startup", ("RTU", "CH", "AHU"), "Provide factory-authorized startup report for each unit.",
     "procedural", None, None, None, "startup_report"),
    ("safety", ("RTU", "CH", "AHU"), "Verify safety controls (low/high pressure, freeze protection) prior to startup.",
     "procedural", None, None, None, "safety_controls"),
]


def _review_all_units(ctx, requirement, submittal_id, context_pool):
    engine = ctx.review_orchestrator._retrieval
    checker = ctx.review_orchestrator._checker

    queries = expand_queries(requirement)
    results = engine.search_multi(
        queries, document_id=submittal_id, document_type="SUBMITTAL", expand_parent=False,
    )
    results = context_pool.enrich(results, requirement, extra_k=12)
    context, anchor_page = merge_retrieval_results(results, top_k=15)
    snippet = results[0].text[:400] if results else ""
    retrieval_page = results[0].page_number if results else 0

    return checker.check_all_units(
        requirement=requirement,
        submittal_context=context,
        page=anchor_page,
        submittal_id=submittal_id,
        retrieval_page=retrieval_page,
        retrieval_snippet=snippet,
    )


def main() -> None:
    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text())
    gt_by_key = {(g["unit"], g["field"]): g for g in ground_truth}

    tmp = tempfile.mkdtemp()
    llm_config = load_llm_config()
    ctx = build_app_context(
        llm=MockLLMClient(),
        llm_config=llm_config,
        sqlite_path=Path(tmp) / "stress.db",
        chroma_path=Path(tmp) / "stress_chroma",
    )
    print(f"Ingesting {SPEC_PDF.name} and {SUBMITTAL_PDF.name} ...")
    spec_id = ctx.ingestion.ingest(SPEC_PDF, "SPEC")
    submittal_id = ctx.ingestion.ingest(SUBMITTAL_PDF, "SUBMITTAL")

    requirement_items = [
        RequirementItem(
            requirement_id=rid, spec_parent_id="stress-spec", section_number="23 70 00",
            requirement_text=text, requirement_type=rtype, comparison_operator=op,
            expected_value=val, unit=unit,
        )
        for rid, _prefixes, text, rtype, val, op, unit, _field in REQUIREMENTS
    ]

    def _search(query, doc_id):
        return ctx.review_orchestrator._retrieval.search_multi(
            [query], document_id=doc_id, document_type="SUBMITTAL", expand_parent=False,
        )

    context_pool = SubmittalContextPool.build(_search, submittal_id, requirement_items)

    results = {}  # (unit, field) -> verdict status
    scored_keys = set()
    print("Running per-unit compliance checks ...")
    for rid, prefixes, text, rtype, val, op, unit, field in REQUIREMENTS:
        req = RequirementItem(
            requirement_id=rid, spec_parent_id="stress-spec", section_number="23 70 00",
            requirement_text=text, requirement_type=rtype, comparison_operator=op,
            expected_value=val, unit=unit,
        )
        verdicts = _review_all_units(ctx, req, submittal_id, context_pool)
        for v in verdicts:
            tag = v.equipment_tag
            if tag is None:
                # No fan-out happened (e.g. retrieval only surfaced one
                # unit's page) — can't attribute to a specific unit.
                continue
            prefix = tag.split("-")[0]
            if prefix not in prefixes:
                continue
            results[(tag, field)] = v
            scored_keys.add((tag, field))

    # --- Score -------------------------------------------------------------
    expected_keys = {k for k in gt_by_key if gt_by_key[k]["expected_status"] != "N/A"}
    correct = 0
    wrong = []
    missing = []
    for key in sorted(expected_keys):
        gt = gt_by_key[key]
        expected = gt["expected_status"]
        got = results.get(key)
        if got is None:
            missing.append((key, expected, None))
            continue
        if got.status == expected:
            correct += 1
        else:
            wrong.append((key, expected, got.status, got.reasoning[:120]))

    total = len(expected_keys)
    print(f"\n=== SCORE: {correct}/{total} = {100 * correct / total:.1f}% ===\n")

    by_type = Counter()
    by_type_total = Counter()
    for (tag, field) in expected_keys:
        prefix = tag.split("-")[0]
        by_type_total[prefix] += 1
        got = results.get((tag, field))
        if got is not None and got.status == gt_by_key[(tag, field)]["expected_status"]:
            by_type[prefix] += 1
    print("By equipment type (table format):")
    print(f"  RTU (wide table, ruled):        {by_type['RTU']}/{by_type_total['RTU']}")
    print(f"  CH  (table-per-unit, ruled):     {by_type['CH']}/{by_type_total['CH']}")
    print(f"  AHU (borderless, plain text):    {by_type['AHU']}/{by_type_total['AHU']}")

    print(f"\nMissing (no verdict attributed to this unit at all): {len(missing)}")
    for key, expected, _ in missing[:30]:
        print(f"  {key} expected={expected}")

    print(f"\nWrong verdicts: {len(wrong)}")
    for key, expected, got, reasoning in wrong[:30]:
        print(f"  {key} expected={expected} got={got} :: {reasoning}")


if __name__ == "__main__":
    main()
