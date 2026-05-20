"""Template-based region classifier for the khata extraction UI.

Picks one of the hardcoded templates in `templates/*.json` based on image
aspect ratio and (optionally) presence of required Kannada keywords in OCR
output, then returns absolute-pixel bounding boxes tagged with a class
(handwritten / printed / signature / stamp).

Pure-Python; no model inference.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def load_templates() -> list[dict]:
    if not TEMPLATES_DIR.exists():
        return []
    out = []
    for p in sorted(TEMPLATES_DIR.glob("*.json")):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    return out


def match_template(img_w: int, img_h: int, ocr_text: str) -> Optional[dict]:
    aspect = img_w / img_h if img_h else 0.0
    for tpl in load_templates():
        m = tpl.get("match", {})
        if not (m.get("min_aspect", 0.0) <= aspect <= m.get("max_aspect", 99.0)):
            continue
        required = m.get("must_contain_kannada") or []
        if required and not all(kw in ocr_text for kw in required):
            continue
        return tpl
    return None


def classified_regions(template: dict, img_w: int, img_h: int) -> list[dict]:
    out = []
    for r in template.get("regions", []):
        x1p, y1p, x2p, y2p = r["bbox_pct"]
        out.append({
            "field": r["field"],
            "class": r["class"],
            "bbox_pct": [x1p, y1p, x2p, y2p],
            "bbox": {
                "x1": int(x1p * img_w),
                "y1": int(y1p * img_h),
                "x2": int(x2p * img_w),
                "y2": int(y2p * img_h),
            },
        })
    return out
