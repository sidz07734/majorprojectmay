"""Unified Khata Verification UI.

Run:   python ui.py
Open:  http://localhost:5001
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import sys
import tempfile
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Khata-Digitalisation-main" / "2D"))

app = Flask(__name__)
CORS(app)

SVG_PATH = ROOT / "extracted_plots" / "extracted_plots.svg"


@app.route("/")
def index():
    return send_from_directory(str(ROOT), "ui.html")


@app.route("/api/extract-khata", methods=["POST"])
def api_extract_khata():
    if "image" not in request.files:
        return jsonify({"error": "No image provided"}), 400
    f = request.files["image"]
    suffix = Path(f.filename).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name
    try:
        from src.extractor import extract
        fields_raw = extract(tmp_path)
        fields = {k: v.value for k, v in fields_raw.items() if v.value}
        confidence = {k: round(v.final_confidence, 2) for k, v in fields_raw.items()}

        # Persist to MySQL using the original uploaded filename as document_id
        db_record_id = None
        try:
            from src.db.schema import ensure_known_columns
            from src.db.repository import save_record
            from src.models import KhataRecord
            ensure_known_columns()
            doc_id = Path(f.filename).stem if f.filename else Path(tmp_path).stem
            record = KhataRecord(
                document_id=doc_id,
                image_path=str(Path(tmp_path).resolve()),
                fields=fields_raw,
            )
            db_record_id = save_record(record)
        except Exception as db_err:
            app.logger.warning(f"DB save skipped: {db_err}")

        # Region classification (hardcoded templates) for the overlay UI.
        regions: list = []
        template_id = None
        try:
            from src.classifier import match_template, classified_regions
            img = cv2.imread(tmp_path)
            if img is not None:
                h, w = img.shape[:2]
                ocr_text = " ".join(v.header_text or "" for v in fields_raw.values()) + " " \
                           + " ".join((v.raw_kannada or "") for v in fields_raw.values())
                tpl = match_template(w, h, ocr_text)
                if tpl:
                    template_id = tpl["template_id"]
                    regions = classified_regions(tpl, w, h)
        except Exception as cls_err:
            app.logger.warning(f"classifier skipped: {cls_err}")

        # Inline the source image so the UI can render overlays without a second request.
        image_b64 = base64.b64encode(Path(tmp_path).read_bytes()).decode()
        image_mime = mimetypes.guess_type(f.filename or "x.jpg")[0] or "image/jpeg"

        return jsonify({
            "fields": fields,
            "confidence": confidence,
            "db_record_id": db_record_id,
            "image_b64": image_b64,
            "image_mime": image_mime,
            "template_id": template_id,
            "regions": regions,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        os.unlink(tmp_path)


@app.route("/api/extract-layout", methods=["POST"])
def api_extract_layout():
    if "image" not in request.files:
        return jsonify({"error": "No image provided"}), 400
    f = request.files["image"]
    suffix = Path(f.filename).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name
    try:
        from plot_core import analyze_plots_with_ocr
        plot_data = analyze_plots_with_ocr(tmp_path)
        svg_content = SVG_PATH.read_text(encoding="utf-8") if SVG_PATH.exists() else ""
        return jsonify({"plots": plot_data, "count": len(plot_data), "svg": svg_content})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        os.unlink(tmp_path)


@app.route("/api/verify", methods=["POST"])
def api_verify():
    data = request.get_json(force=True)
    from verify import compare
    result = compare(
        data.get("khata_fields", {}),
        data.get("plot_data", {}),
        target_plot_number=data.get("plot_number"),
    )
    return jsonify(result)


if __name__ == "__main__":
    print("=" * 50)
    print("  Khata Verification UI")
    print("  http://localhost:5001")
    print("=" * 50)
    app.run(debug=False, port=5001)
