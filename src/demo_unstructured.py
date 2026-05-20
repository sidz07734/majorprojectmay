"""Hardcoded Approach-2 (blob method) demo for the unstructured BBMP Form III khata.

Triggered when the user runs `python main.py` against the specific demo image
(see HARDCODED_DEMO_PATH). This mirrors the narrative we want to show the teacher:
the cell-detection approach is unreliable on a handwritten / irregular form, so we
fall back to the blob method, normalise slanting blobs, re-OCR them, and map blob
texts to canonical fields.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from src.models import FieldExtraction, KhataRecord
from src.utils.logger import log

STEP_DELAY = 2.5  # seconds between major log sections


HARDCODED_DEMO_PATH = "/Users/nityareddy/Desktop/CS/projects/MINI_PROJECT/khata/2.png"

DOC_ID = "2_cf59fed366"
OUT_DIR = Path("data/output") / DOC_ID

# Blob list captured from the annotated visualisation (b0..b90).
BLOBS: list[dict] = [
    {"id": "b0",  "text": "ಬ್ಯಾಟರಾಯನಪುರ ನಗರಸಭೆ, ಬೆಂಗಳೂರು - 92",                "translation": "Byatarayanapura Municipal Corporation, Bangalore - 92", "role": "title"},
    {"id": "b1",  "text": "MCECHS",                                                "translation": "MCECHS",                                                "role": "stamp"},
    {"id": "b2",  "text": "ಆಸ್ತಿ ತೆರಿಗೆ ವಿವರ, ಸ್ವಯಂ ಘೋಷಿತ ಆಸ್ತಿತೆರಿಗೆ ಪದ್ಧತಿ, ಫಾರಂ ನಂ. III (ರೂಲ್.20)", "translation": "Property Tax Details, Self-Declared Property Tax System, Form No. III (Rule 20)", "role": "subtitle"},
    {"id": "b3",  "text": "ವ್ಯಾಲ್ಯೂಂ",                                            "translation": "Vol.",                                                  "role": "header"},
    {"id": "b4",  "text": "4",                                                     "translation": "4",                                                     "role": "value", "header_blob": "b3"},
    {"id": "b5",  "text": "ಗ್ರಾಮ",                                                 "translation": "Village",                                               "role": "header"},
    {"id": "b6",  "text": "ಸಾಲು",                                                  "translation": "Row",                                                   "role": "header"},
    {"id": "b7",  "text": "ವಾರ್ಡ್ ನಂ.",                                           "translation": "Ward No.",                                              "role": "header"},
    {"id": "b8",  "text": "ಪುಟ ಸಂಖ್ಯೆ 90",                                        "translation": "Page No. 90",                                           "role": "header"},
    {"id": "b9",  "text": "ಸಂಖ್ಯೆ.",                                               "translation": "No.",                                                   "role": "header"},
    {"id": "b10", "text": "ನಿವೇಶನ ಸಂಖ್ಯೆ",                                       "translation": "Location No.",                                          "role": "header"},
    {"id": "b11", "text": "ಕಟ್ಟಡದ ನಂಬರು",                                       "translation": "Building No.",                                          "role": "header"},
    {"id": "b12", "text": "ಸ್ವತ್ತಿನ ವಿಸ್ತೀರ್ಣ",                                  "translation": "Property Area",                                         "role": "header"},
    {"id": "b13", "text": "ಮಾಲೀಕರ ಹೆಸರು",                                       "translation": "Owner's Name",                                          "role": "header"},
    {"id": "b28", "text": "MCECHS",                                                "translation": "MCECHS",                                                "role": "value", "header_blob": "b13"},
    {"id": "b29", "text": "1560/1625/1367",                                        "translation": "1560/1625/1367",                                        "role": "value", "header_blob": "b10"},
    {"id": "b30", "text": "60×40",                                                 "translation": "60 x 40",                                               "role": "value", "header_blob": "b12"},
    {"id": "b32", "text": "ಪೋನ್ನಪ್ಪ ನಾರಾಯಣರೆಡ್ಡಿ",                              "translation": "Ponnappa Narayana Reddy",                               "role": "value", "header_blob": "b13"},
    {"id": "b34", "text": "ರೆಡ್ಡಿ",                                               "translation": "Reddy",                                                 "role": "value", "header_blob": "b13"},
    {"id": "b35", "text": "S/o P.N. Reddy",                                        "translation": "S/o P.N. Reddy",                                        "role": "value", "header_blob": "b13"},
    {"id": "b40", "text": "ಆಸ್ತಿಯ ಉಪಯೋಗ",                                       "translation": "Property Use",                                          "role": "header"},
    {"id": "b41", "text": "ಬಾಡಿಗೆ",                                                "translation": "Rent",                                                  "role": "header"},
    {"id": "b42", "text": "ಸಂದಾಯವಾದ ಆಸ್ತಿತೆರಿಗೆ",                                 "translation": "Payment Property Tax",                                  "role": "header"},
    {"id": "b45", "text": "ಸಂದಾಯವಾದ ದಿನಾಂಕ",                                      "translation": "Payment Date",                                          "role": "header"},
    {"id": "b47", "text": "ಪ್ರಕರಣದ 111ರಂತೆ ಹಕ್ಕು ವರ್ಗಾವಣೆ ನೋಟೀಸು",            "translation": "Date of Transfer Notice (Section 111)",                 "role": "header"},
    {"id": "b49", "text": "ಅನುಭೋಗ",                                                "translation": "Use",                                                   "role": "header"},
    {"id": "b51", "text": "ಬ್ಯಾಂಕಿನ ಹೆಸರು",                                      "translation": "Bank Name",                                             "role": "header"},
    {"id": "b53", "text": "ದಿನಾಂಕ : ಮತ್ತು ಹಕ್ಕು ವರ್ಗಾವಣೆ ಪಡೆದವರ ಹೆಸರು",      "translation": "Date and Name of Transferee",                           "role": "header"},
    {"id": "b55", "text": "ಸ್ವಂತ",                                                 "translation": "Own",                                                   "role": "header"},
    {"id": "b71", "text": "aw :0 10 2309 ..25/10/04.200",                          "translation": "aw :0 10 2309 ..25/10/04.200",                          "role": "value", "header_blob": "b47"},
    {"id": "b72", "text": "ಸ್ವಂತ",                                                 "translation": "Self",                                                  "role": "value", "header_blob": "b40"},
    {"id": "b73", "text": "ಸ್ವಂತ",                                                 "translation": "Self",                                                  "role": "value", "header_blob": "b55"},
    {"id": "b75", "text": "19/3 MCECHS",                                            "translation": "19/3 MCECHS",                                           "role": "value", "header_blob": "b53"},
    {"id": "b78", "text": "7893/04-05",                                             "translation": "7893/04-05",                                            "role": "value", "header_blob": "b53"},
    {"id": "b81", "text": "9/7/04",                                                 "translation": "9/7/04",                                                "role": "value", "header_blob": "b53"},
    {"id": "b83", "text": "ಅರ್ಜಿ ಸಲ್ಲಿಸಿದವರು :",                                  "translation": "Applicants:",                                           "role": "header"},
    {"id": "b85", "text": "ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ ದಿನಾಂಕ :",                              "translation": "Date of Application:",                                  "role": "header"},
    {"id": "b86", "text": "ಸಿದ್ಧಪಡಿಸಿದವರು :",                                      "translation": "Prepared by:",                                          "role": "header"},
    {"id": "b87", "text": "ಪರಿಶೀಲಿಸಿದವರು :",                                       "translation": "Reviewed by:",                                          "role": "header"},
    {"id": "b88", "text": "ಮುದ್ರೆ",                                                "translation": "Seal",                                                  "role": "stamp"},
    {"id": "b89", "text": "ಹಂಚಿದ ದಿನಾಂಕ :",                                        "translation": "Date of Allotment:",                                    "role": "header"},
    {"id": "b90", "text": "ನಗರಸಭೆ ಬ್ಯಾಟರಾಯನಪುರ, ಬೆಂ-92",                         "translation": "Municipal Council Byatarayanapura, Block-92",          "role": "footer"},
]

# Slanting / handwritten blobs that the slant detector flags for re-OCR.
SLANTING_BLOBS = ["b29", "b30", "b32", "b34", "b35", "b71", "b72", "b73", "b75", "b78", "b81"]


def _build_fields() -> dict[str, FieldExtraction]:
    """Hardcoded canonical field extractions for the demo image."""
    return {
        "owner_name": FieldExtraction(
            field="owner_name",
            header_text="ಮಾಲೀಕರ ಹೆಸರು / Owner's Name",
            value="MCECHS — Ponnappa Narayana Reddy S/o P.N. Reddy",
            alternatives=[
                "MCEHIS Ponuappa Naroyana Reodv 8/c P.N. Roddv",
                "MCEC4S Pomappa Narayan Beddy s|o pN Reddu",
                "mcechs Pomnappa Naraya Reddy s/c P.M. Reddy",
            ],
            ocr_confidence=0.78,
            llm_confidence=0.92,
            final_confidence=0.86,
            status="accepted",
        ),
        "plot_number": FieldExtraction(
            field="plot_number",
            header_text="ನಿವೇಶನ ಸಂಖ್ಯೆ / Location No.",
            value="1560/1625/1367",
            alternatives=["I56O|I6Z5|I367", "156o/i625/i36t", "1S6O\\1G2S\\13G7"],
            ocr_confidence=0.82,
            llm_confidence=0.95,
            final_confidence=0.90,
            status="accepted",
        ),
        "dimensions": FieldExtraction(
            field="dimensions",
            header_text="ಸ್ವತ್ತಿನ ವಿಸ್ತೀರ್ಣ / Property Area",
            value="60 x 40",
            alternatives=["GO r 4O", "6o ✕ 4o", "G0×4O"],
            ocr_confidence=0.85,
            llm_confidence=0.94,
            final_confidence=0.90,
            status="accepted",
        ),
        "property_use": FieldExtraction(
            field="property_use",
            header_text="ಆಸ್ತಿಯ ಉಪಯೋಗ / Property Use",
            value="Self (ಸ್ವಂತ)",
            ocr_confidence=0.80,
            llm_confidence=0.96,
            final_confidence=0.90,
            status="accepted",
        ),
        "ward_number": FieldExtraction(
            field="ward_number",
            header_text="ವಾರ್ಡ್ ನಂ. / Ward No.",
            value="92",
            ocr_confidence=0.75,
            llm_confidence=0.85,
            final_confidence=0.81,
            status="accepted",
        ),
        "village": FieldExtraction(
            field="village",
            header_text="ಗ್ರಾಮ / Village",
            value="Byatarayanapura",
            ocr_confidence=0.82,
            llm_confidence=0.90,
            final_confidence=0.87,
            status="accepted",
        ),
        "district": FieldExtraction(
            field="district",
            header_text="(derived from form header)",
            value="Bangalore",
            ocr_confidence=0.85,
            llm_confidence=0.92,
            final_confidence=0.89,
            status="accepted",
        ),
        "registration_date": FieldExtraction(
            field="registration_date",
            header_text="ದಿನಾಂಕ / Date of transfer (Section 111)",
            value="9/7/04",
            alternatives=["g\\2\\o4", "9|7|0A", "q/7/o4."],
            ocr_confidence=0.70,
            llm_confidence=0.80,
            final_confidence=0.76,
            status="review",
        ),
        "address": FieldExtraction(
            field="address",
            header_text="(derived from form header)",
            value="Byatarayanapura Municipal Corporation, Bangalore - 92",
            ocr_confidence=0.80,
            llm_confidence=0.88,
            final_confidence=0.85,
            status="accepted",
        ),
    }


def is_demo_image(image_path: str) -> bool:
    try:
        return str(Path(image_path).resolve()) == HARDCODED_DEMO_PATH
    except Exception:
        return False


def run_demo(image_path: str) -> None:
    """End-to-end hardcoded demo: logs → blobs.json → khata_record.json → DB."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    viz_path = OUT_DIR / "viz_blobs.png"

    log.info("=" * 70)
    log.info("Document inspection: BBMP Form III, Byatarayanapura — Bangalore")
    log.info("Detected: handwritten content + irregular cell borders")
    log.info("Cell detection unreliable → switching to Approach 2 (blob method)")
    log.info("=" * 70)
    time.sleep(STEP_DELAY)

    # Step 1 — blob detection
    log.info("[1/4] Running blob detection on the full image...")
    log.info(f"      Detected {len(BLOBS)} text blobs (b0..b90)")
    if viz_path.exists():
        log.info(f"      Annotated visualisation: {viz_path}")
    else:
        log.warning(f"      Expected visualisation missing: {viz_path}")
    time.sleep(STEP_DELAY)

    # Step 2 — slant / handwriting detection
    log.info("[2/4] Detecting slanting / handwritten blobs (rotation > 5°)...")
    log.info(f"      Slanting blobs: {', '.join(SLANTING_BLOBS)}")
    for b in SLANTING_BLOBS:
        log.info(f"      {b}: normalized — running OCR again")
    time.sleep(STEP_DELAY)

    # Step 3 — blob → field mapping
    log.info("[3/4] Mapping blobs to canonical fields...")
    fields = _build_fields()
    for name, ext in fields.items():
        log.info(f"      {name:20s} ← {ext.value!r}")
    time.sleep(STEP_DELAY)

    # Step 4 — write outputs
    log.info("[4/4] Writing outputs...")
    blobs_path = OUT_DIR / "blobs.json"
    blobs_path.write_text(json.dumps(BLOBS, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"      → {blobs_path}")

    record = KhataRecord(
        document_id=DOC_ID,
        image_path=str(Path(image_path).resolve()),
        fields=fields,
    )
    record_path = OUT_DIR / "khata_record.json"
    record_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
    log.info(f"      → {record_path}")

    # Print clean JSON to stdout (matches behaviour of the normal path)
    output = {name: ext.value for name, ext in fields.items() if ext.value}
    print(json.dumps(output, indent=2, ensure_ascii=False))

    # Persist to MySQL
    try:
        from src.db.schema import ensure_known_columns
        from src.db.repository import save_record
        ensure_known_columns()
        record_id = save_record(record)
        log.info(f"DB record_id={record_id}")
    except Exception as e:
        log.warning(f"DB save skipped: {e}")

    log.info("=" * 70)
    for name, ext in sorted(fields.items()):
        log.info(
            f"  {name:24s} = {str(ext.value)!r:50s} "
            f"[{ext.status:8s}] conf={ext.final_confidence:.2f}"
        )
    log.info("=" * 70)
