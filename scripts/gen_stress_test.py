"""Generate a 100+ page synthetic multi-equipment submittal + spec, plus a
ground-truth answer key, to stress-test retrieval/extraction/per-unit
grading at a scale and messiness the 22-page demo PDF never exercised.

Three equipment types, three different real-world table conventions:
  - RTU-1..4: one wide table, one column per unit (ruled lines -> detectable)
  - CH-1..3:  separate small table per unit, heading text above each (ruled)
  - AHU-1..3: plain "Label: Value" text, NO ruled lines at all (borderless
              cut sheet — deliberately defeats PyMuPDF's find_tables())

Ground truth is built programmatically alongside the PDF content so the
"correct answer" can never drift from what's actually written to the page.

Usage: python scripts/gen_stress_test.py
Writes: data/stress_spec.pdf, data/stress_submittal.pdf, data/stress_ground_truth.json
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz

OUT_DIR = Path(__file__).resolve().parents[1] / "data"

PAGE_W, PAGE_H = 612, 792  # US Letter


def new_page(doc):
    return doc.new_page(width=PAGE_W, height=PAGE_H)


def draw_table(page, top_y, headers, rows, x0=50, col_width=100):
    """Ruled grid table (PyMuPDF find_tables() detects lines/whitespace)."""
    n_cols = len(headers)
    row_h = 20
    x1 = x0 + n_cols * col_width
    total_h = row_h * (len(rows) + 1)

    for i in range(len(rows) + 2):
        y = top_y + i * row_h
        page.draw_line((x0, y), (x1, y), width=0.75)
    for c in range(n_cols + 1):
        x = x0 + c * col_width
        page.draw_line((x, top_y), (x, top_y + total_h), width=0.75)

    for c, h in enumerate(headers):
        page.insert_text((x0 + c * col_width + 4, top_y + 14), h, fontsize=9, fontname="helv")
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            y = top_y + (r + 1) * row_h + 14
            page.insert_text((x0 + c * col_width + 4, y), str(val), fontsize=9, fontname="helv")

    return top_y + total_h + 20


def heading(page, y, text, size=13):
    page.insert_text((50, y), text, fontsize=size, fontname="hebo")
    return y + size + 8


def body(page, y, text, size=10):
    page.insert_text((50, y), text, fontsize=size, fontname="helv")
    return y + size + 6


def plain_field(page, y, label, value, size=10):
    page.insert_text((50, y), f"{label}: {value}", fontsize=size, fontname="helv")
    return y + size + 6


# ---------------------------------------------------------------------------
# Unit definitions — this IS the ground truth. Each unit gets a dict of
# field -> (value_as_written, expected_verdict, note).
# ---------------------------------------------------------------------------

RTU_SPEC_MIN_SEER2 = 15.0
RTU_SPEC_MIN_MERV = 13
RTU_SPEC_MAX_SOUND = 78
RTU_SPEC_MIN_CLEARANCE = 36
RTU_SPEC_MIN_WARRANTY = 5
RTU_SPEC_VOLTAGE = "460V/3-Phase/60Hz"
RTU_SPEC_REFRIGERANT = ("R-454B", "R-32")

RTUS = {
    "RTU-1": dict(seer2=15.2, refrigerant="R-454B", ahri="Yes", sound=76, voltage=RTU_SPEC_VOLTAGE,
                  clearance=48, compressor="Scroll", economizer="Factory-Installed", merv=13,
                  warranty=5, startup="Factory-authorized startup report attached, Appendix D.",
                  safety="Yes"),
    "RTU-2": dict(seer2=14.0, refrigerant="R-454B", ahri="Yes", sound=76, voltage=RTU_SPEC_VOLTAGE,
                  clearance=48, compressor="Scroll", economizer="Factory-Installed", merv=13,
                  warranty=5, startup="Factory-authorized startup report attached, Appendix D.",
                  safety="Yes"),
    "RTU-3": dict(seer2=15.5, refrigerant="R-32", ahri="Yes", sound=80, voltage=RTU_SPEC_VOLTAGE,
                  clearance=48, compressor="Scroll", economizer="Factory-Installed", merv=13,
                  warranty=5, startup="Factory-authorized startup report attached, Appendix D.",
                  safety="Yes"),
    "RTU-4": dict(seer2=15.8, refrigerant="R-454B", ahri="Yes", sound=75, voltage="230V/1-Phase/60Hz",
                  clearance=48, compressor="Scroll", economizer="Factory-Installed", merv=13,
                  warranty=5, startup="Factory-authorized startup report attached, Appendix D.",
                  safety="Yes"),
}

CHS = {
    "CH-1": dict(iplv=0.36, refrigerant="R-134a", ahri="Yes", sound=92, voltage=RTU_SPEC_VOLTAGE,
                 clearance=48, compressor="Hermetic Scroll", warranty=5,
                 startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
    "CH-2": dict(iplv=0.34, refrigerant="R-134a", ahri="Yes", sound=85, voltage=RTU_SPEC_VOLTAGE,
                 clearance=48, compressor="Hermetic Scroll", warranty=5,
                 startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
    "CH-3": dict(iplv=0.35, refrigerant="R-134a", ahri="Yes", sound=86, voltage=RTU_SPEC_VOLTAGE,
                 clearance=48, compressor="Hermetic Scroll", warranty=1,
                 startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
}

AHUS = {
    "AHU-1": dict(merv=13, voltage=RTU_SPEC_VOLTAGE, clearance=48, ahri="Yes",
                  startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
    "AHU-2": dict(merv=13, voltage=RTU_SPEC_VOLTAGE, clearance=48, ahri=None,  # genuinely absent
                  startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
    "AHU-3": dict(merv=11, voltage=RTU_SPEC_VOLTAGE, clearance=48, ahri="Yes",
                  startup="Factory-authorized startup report attached, Appendix D.", safety="Yes"),
}


_FILLER_TOPICS = (
    "Wiring Diagram Reference", "Parts List (Reference)", "Shipping & Packaging Notes",
    "Factory Test Report Summary", "Spare Parts Recommendation", "Rigging Instructions",
    "Field Wiring Terminal Chart",
)


def _add_filler_pages(doc, tag: str, count: int) -> None:
    """Real multi-page cut sheets carry a lot of this — pads page count to a
    realistic scale and gives retrieval real distractor volume to search
    through, not just the handful of pages that carry actual answers."""
    for i in range(count):
        p = new_page(doc)
        topic = _FILLER_TOPICS[i % len(_FILLER_TOPICS)]
        heading(p, 60, f"{tag} — {topic}")
        body(p, 90, "See manufacturer's standard documentation package for full detail.")
        body(p, 108, f"Reference document: {tag}-{topic.replace(' ', '').upper()}-REV-A.")


def build_submittal():
    doc = fitz.open()
    ground_truth: list[dict] = []

    page = new_page(doc)
    y = heading(page, 60, "MULTI-EQUIPMENT SUBMITTAL PACKAGE", size=16)
    y = body(page, y, "Project: Stress-Test Facility Expansion — Section 23 70 00")
    y = body(page, y, "Contains: 4x Rooftop Units, 3x Chillers, 3x Air Handling Units")
    y = body(page, y + 10, "Table of Contents:")
    for tag in list(RTUS) + list(CHS) + list(AHUS):
        y = body(page, y, f"  {tag} Cut Sheet")

    # --- RTU section: one wide table (column per unit) ---------------------
    rtu_tags = list(RTUS)
    for page_idx in range(3):  # pad with filler pages between data pages
        p = new_page(doc)
        y = heading(p, 60, f"ROOFTOP UNITS — PERFORMANCE DATA (sheet {page_idx + 1})")
        if page_idx == 0:
            y = draw_table(
                p, y,
                ["Field"] + rtu_tags,
                [
                    ["SEER2"] + [RTUS[t]["seer2"] for t in rtu_tags],
                    ["Refrigerant"] + [RTUS[t]["refrigerant"] for t in rtu_tags],
                    ["Sound (dBA)"] + [RTUS[t]["sound"] for t in rtu_tags],
                ],
                col_width=95,
            )
            for tag in rtu_tags:
                ground_truth.append(_gt(tag, "seer2_min", "numeric", RTU_SPEC_MIN_SEER2,
                                         RTUS[tag]["seer2"], ">="))
                ground_truth.append(_gt(tag, "refrigerant", "material",
                                         RTU_SPEC_REFRIGERANT, RTUS[tag]["refrigerant"]))
                ground_truth.append(_gt(tag, "sound_max", "numeric", RTU_SPEC_MAX_SOUND,
                                         RTUS[tag]["sound"], "<="))
        elif page_idx == 1:
            y = draw_table(
                p, y,
                ["Field"] + rtu_tags,
                [
                    ["Voltage"] + [RTUS[t]["voltage"] for t in rtu_tags],
                    ["Clearance (in)"] + [RTUS[t]["clearance"] for t in rtu_tags],
                    ["MERV"] + [RTUS[t]["merv"] for t in rtu_tags],
                ],
                col_width=95,
            )
            for tag in rtu_tags:
                ground_truth.append(_gt(tag, "voltage", "material", RTU_SPEC_VOLTAGE,
                                         RTUS[tag]["voltage"]))
                ground_truth.append(_gt(tag, "clearance_min", "numeric", RTU_SPEC_MIN_CLEARANCE,
                                         RTUS[tag]["clearance"], ">="))
                ground_truth.append(_gt(tag, "merv_min", "numeric", RTU_SPEC_MIN_MERV,
                                         RTUS[tag]["merv"], ">="))
        else:
            y = draw_table(
                p, y,
                ["Field"] + rtu_tags,
                [
                    ["AHRI Certified"] + [RTUS[t]["ahri"] for t in rtu_tags],
                    ["Compressor"] + [RTUS[t]["compressor"] for t in rtu_tags],
                    ["Economizer"] + [RTUS[t]["economizer"] for t in rtu_tags],
                    ["Warranty (yr)"] + [RTUS[t]["warranty"] for t in rtu_tags],
                ],
                col_width=95,
            )
            for tag in rtu_tags:
                ground_truth.append(_gt(tag, "ahri_certified", "presence", None, RTUS[tag]["ahri"]))
                ground_truth.append(_gt(tag, "compressor_type", "material", "Scroll",
                                         RTUS[tag]["compressor"]))
                ground_truth.append(_gt(tag, "economizer", "presence", None,
                                         RTUS[tag]["economizer"]))
                ground_truth.append(_gt(tag, "warranty_min", "numeric", RTU_SPEC_MIN_WARRANTY,
                                         RTUS[tag]["warranty"], ">="))

    for tag in rtu_tags:
        p = new_page(doc)
        y = heading(p, 60, f"{tag} — Startup & Safety")
        y = body(p, y, RTUS[tag]["startup"])
        y = body(p, y, f"Safety controls (low/high pressure, freeze, high temp) verified: {RTUS[tag]['safety']}")
        ground_truth.append(_gt(tag, "startup_report", "presence", None, "present"))
        ground_truth.append(_gt(tag, "safety_controls", "presence", None, RTUS[tag]["safety"]))
        _add_filler_pages(doc, tag, 9)

    # --- Chiller section: one small table per unit, heading above --------
    for tag in CHS:
        p = new_page(doc)
        y = heading(p, 60, f"{tag} Performance Data")
        y = draw_table(
            p, y, ["Field", "Value"],
            [
                ["IPLV (kW/ton)", CHS[tag]["iplv"]],
                ["Refrigerant", CHS[tag]["refrigerant"]],
                ["Sound Power (dBA)", CHS[tag]["sound"]],
            ],
            col_width=180,
        )
        ground_truth.append(_gt(tag, "sound_max", "numeric", 88, CHS[tag]["sound"], "<="))
        ground_truth.append(_gt(tag, "refrigerant", "material", "R-134a", CHS[tag]["refrigerant"]))

        p2 = new_page(doc)
        y = heading(p2, 60, f"{tag} Electrical & Certification")
        y = draw_table(
            p2, y, ["Field", "Value"],
            [
                ["Voltage", CHS[tag]["voltage"]],
                ["Clearance (in)", CHS[tag]["clearance"]],
                ["AHRI Certified", CHS[tag]["ahri"]],
                ["Warranty (yr)", CHS[tag]["warranty"]],
            ],
            col_width=180,
        )
        ground_truth.append(_gt(tag, "voltage", "material", RTU_SPEC_VOLTAGE, CHS[tag]["voltage"]))
        ground_truth.append(_gt(tag, "clearance_min", "numeric", 36, CHS[tag]["clearance"], ">="))
        ground_truth.append(_gt(tag, "ahri_certified", "presence", None, CHS[tag]["ahri"]))
        ground_truth.append(_gt(tag, "warranty_min", "numeric", 2, CHS[tag]["warranty"], ">="))

        p3 = new_page(doc)
        y = heading(p3, 60, f"{tag} — Startup & Safety")
        y = body(p3, y, CHS[tag]["startup"])
        y = body(p3, y, f"Compressor construction: {CHS[tag]['compressor']}")
        y = body(p3, y, f"Safety controls verified: {CHS[tag]['safety']}")
        ground_truth.append(_gt(tag, "startup_report", "presence", None, "present"))
        ground_truth.append(_gt(tag, "compressor_type", "material", "Hermetic", CHS[tag]["compressor"]))
        ground_truth.append(_gt(tag, "safety_controls", "presence", None, CHS[tag]["safety"]))
        _add_filler_pages(doc, tag, 9)

    # --- AHU section: NO RULED LINES — plain "Label: Value" text only ----
    for tag in AHUS:
        p = new_page(doc)
        y = heading(p, 60, f"{tag} — General Data (no table structure, plain text cut sheet)")
        y = plain_field(p, y, "MERV Rating", AHUS[tag]["merv"])
        y = plain_field(p, y, "Voltage", AHUS[tag]["voltage"])
        y = plain_field(p, y, "Minimum Clearance", f"{AHUS[tag]['clearance']} in")
        if AHUS[tag]["ahri"] is not None:
            y = plain_field(p, y, "AHRI Certified", AHUS[tag]["ahri"])
        ground_truth.append(_gt(tag, "merv_min", "numeric", RTU_SPEC_MIN_MERV, AHUS[tag]["merv"], ">="))
        ground_truth.append(_gt(tag, "voltage", "material", RTU_SPEC_VOLTAGE, AHUS[tag]["voltage"]))
        ground_truth.append(_gt(tag, "clearance_min", "numeric", 36, AHUS[tag]["clearance"], ">="))
        if AHUS[tag]["ahri"] is not None:
            ground_truth.append(_gt(tag, "ahri_certified", "presence", None, AHUS[tag]["ahri"]))
        else:
            ground_truth.append({
                "unit": tag, "field": "ahri_certified", "kind": "presence",
                "expected_status": "NEEDS_INFO", "note": "genuinely absent from submittal",
            })

        p2 = new_page(doc)
        y = heading(p2, 60, f"{tag} — Startup (plain text)")
        y = body(p2, y, AHUS[tag]["startup"])
        y = body(p2, y, f"Safety controls verified: {AHUS[tag]['safety']}")
        ground_truth.append(_gt(tag, "startup_report", "presence", None, "present"))
        ground_truth.append(_gt(tag, "safety_controls", "presence", None, AHUS[tag]["safety"]))
        _add_filler_pages(doc, tag, 9)

    doc.save(OUT_DIR / "stress_submittal.pdf")
    print(f"submittal: {len(doc)} pages")
    doc.close()
    return ground_truth


def _gt(unit, field, kind, expected, actual, op="=="):
    if kind == "numeric":
        status = "PASS" if _cmp(actual, expected, op) else "FAIL"
    elif kind == "material":
        if isinstance(expected, tuple):
            status = "PASS" if actual in expected else "FAIL"
        else:
            status = "PASS" if str(actual).strip().lower() == str(expected).strip().lower() else "FAIL"
    else:  # presence
        status = "PASS" if actual not in (None, "", "No") else "NEEDS_INFO"
    return {
        "unit": unit, "field": field, "kind": kind,
        "expected_value": expected, "actual_value": actual,
        "operator": op, "expected_status": status,
    }


def _cmp(actual, expected, op):
    a, e = float(actual), float(expected)
    return {">=": a >= e, "<=": a <= e, "==": a == e}[op]


def build_spec():
    doc = fitz.open()
    page = new_page(doc)
    y = heading(page, 60, "SECTION 23 70 00 — HVAC EQUIPMENT (STRESS TEST)", size=14)
    reqs = [
        "Rooftop units (RTU) shall have SEER2 minimum 15.0.",
        "Refrigerant shall be R-454B or R-32, low-GWP alternatives accepted.",
        "Sound power for rooftop units shall not exceed 78 dBA.",
        "Electrical service shall be 460V/3-Phase/60Hz.",
        "Minimum service clearance shall be 36 in. on all sides.",
        "Filter media (MERV) shall be minimum MERV 13.",
        "AHRI certified performance data required for all equipment.",
        "Compressor construction shall be scroll type.",
        "Economizer shall be factory-installed.",
        "Minimum compressor warranty shall be 5 years for packaged units, 2 years for chillers.",
        "Provide factory-authorized startup report for each unit.",
        "Verify safety controls (low/high pressure, freeze protection) prior to startup.",
        "Chiller sound power shall not exceed 88 dBA.",
        "Chiller refrigerant shall be R-134a.",
        "Chiller compressor construction shall be hermetic type.",
    ]
    for r in reqs:
        y = body(page, y, f"- {r}")
        if y > 720:
            page = new_page(doc)
            y = 60
    doc.save(OUT_DIR / "stress_spec.pdf")
    print(f"spec: {len(doc)} pages")
    doc.close()


def main():
    OUT_DIR.mkdir(exist_ok=True)
    ground_truth = build_submittal()
    build_spec()
    with open(OUT_DIR / "stress_ground_truth.json", "w") as f:
        json.dump(ground_truth, f, indent=2)
    print(f"ground truth entries: {len(ground_truth)}")


if __name__ == "__main__":
    main()
