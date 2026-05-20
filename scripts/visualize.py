"""Render annotated overlays on the original image so you can eyeball what the pipeline saw.

Usage:
    python scripts/visualize.py <output_dir>

Reads blobs.json / headers.json / zones.json / stamps.json from <output_dir> plus
the original image (path stored in khata_record.json) and writes:
    <output_dir>/viz_blobs.png      — every blob (green) labelled with id
    <output_dir>/viz_headers.png    — headers (blue) + their candidates (orange)
    <output_dir>/viz_full.png       — everything overlaid (zones + blobs + headers + stamps)

OpenCV's putText can't render Kannada — labels show the blob ID and field name (ASCII).
Use blobs.json to cross-reference id → original text.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

THIS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(THIS))


GREEN = (0, 200, 0)
BLUE = (220, 70, 0)
ORANGE = (0, 140, 255)
RED = (60, 60, 230)
PURPLE = (200, 60, 200)
GREY = (120, 120, 120)


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _draw_blob(img, blob, color, thickness=1, label=None):
    bb = blob["bbox"]
    x1, y1, x2, y2 = bb["x1"], bb["y1"], bb["x2"], bb["y2"]
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
    if label:
        cv2.rectangle(img, (x1, y1 - 18), (x1 + 8 * len(label) + 6, y1), color, -1)
        cv2.putText(img, label, (x1 + 3, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)


def _draw_zone(img, zone, color):
    bb = zone["bbox"]
    x1, y1, x2, y2 = bb["x1"], bb["y1"], bb["x2"], bb["y2"]
    cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
    cv2.putText(img, zone["name"].upper(), (x1 + 8, y1 + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)


def _draw_stamp(img, stamp):
    bb = stamp["bbox"]
    cx = (bb["x1"] + bb["x2"]) // 2
    cy = (bb["y1"] + bb["y2"]) // 2
    r = (bb["x2"] - bb["x1"]) // 2
    cv2.circle(img, (cx, cy), r, RED, 3)
    cv2.putText(img, "STAMP", (bb["x1"], max(15, bb["y1"] - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2, cv2.LINE_AA)


def visualize(output_dir: Path) -> None:
    record = _load_json(output_dir / "khata_record.json")
    image_path = record["image_path"]
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(image_path)

    blobs = _load_json(output_dir / "blobs.json")
    zones = _load_json(output_dir / "zones.json")
    headers = _load_json(output_dir / "headers.json")
    candidates = _load_json(output_dir / "candidates.json")

    blobs_by_id = {b["id"]: b for b in blobs}
    header_blob_ids = {h["blob_id"] for h in headers}

    # 1) Blobs only
    img1 = image.copy()
    for b in blobs:
        _draw_blob(img1, b, GREEN, 1, b["id"])
    cv2.imwrite(str(output_dir / "viz_blobs.png"), img1)
    print(f"✓ {output_dir / 'viz_blobs.png'} ({len(blobs)} blobs)")

    # 2) Headers + their candidates
    img2 = image.copy()
    # Draw all blobs faintly first
    for b in blobs:
        _draw_blob(img2, b, GREY, 1, None)

    for h in headers:
        if h["blob_id"] not in blobs_by_id:
            continue
        hb = blobs_by_id[h["blob_id"]]
        _draw_blob(img2, hb, BLUE, 3, f"{h['canonical_field']}({h['confidence']:.2f})")

        # arrow from header to each candidate
        cands = candidates.get(h["canonical_field"], [])
        for c in cands[:5]:
            cb = blobs_by_id.get(c["blob_id"])
            if cb is None:
                continue
            _draw_blob(img2, cb, ORANGE, 2, c["blob_id"])
            hb_box = hb["bbox"]
            cb_box = cb["bbox"]
            p1 = (int((hb_box["x1"] + hb_box["x2"]) / 2), int((hb_box["y1"] + hb_box["y2"]) / 2))
            p2 = (int((cb_box["x1"] + cb_box["x2"]) / 2), int((cb_box["y1"] + cb_box["y2"]) / 2))
            cv2.arrowedLine(img2, p1, p2, ORANGE, 1, tipLength=0.04)

    cv2.imwrite(str(output_dir / "viz_headers.png"), img2)
    print(f"✓ {output_dir / 'viz_headers.png'} ({len(headers)} headers, candidates → arrows)")

    # 3) Full overlay
    img3 = image.copy()
    for z in zones:
        _draw_zone(img3, z, PURPLE)
    for b in blobs:
        is_header = b["id"] in header_blob_ids
        _draw_blob(img3, b, BLUE if is_header else GREEN, 2 if is_header else 1, b["id"])
    for h in headers:
        if h["blob_id"] not in blobs_by_id:
            continue
        hb = blobs_by_id[h["blob_id"]]
        bb = hb["bbox"]
        cv2.putText(img3, h["canonical_field"], (bb["x1"], bb["y2"] + 14),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, BLUE, 1, cv2.LINE_AA)
    for s in (output_dir / "khata_record.json").exists() and record.get("stamps", []) or []:
        _draw_stamp(img3, s)

    legend_y = 40
    cv2.rectangle(img3, (10, 10), (380, 130), (255, 255, 255), -1)
    cv2.rectangle(img3, (10, 10), (380, 130), (0, 0, 0), 1)
    for label, color in [("blob", GREEN), ("header", BLUE), ("zone", PURPLE), ("stamp", RED)]:
        cv2.rectangle(img3, (20, legend_y - 12), (40, legend_y + 2), color, -1)
        cv2.putText(img3, label, (50, legend_y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
        legend_y += 25

    cv2.imwrite(str(output_dir / "viz_full.png"), img3)
    print(f"✓ {output_dir / 'viz_full.png'} (everything)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/visualize.py <output_dir>")
        sys.exit(1)
    visualize(Path(sys.argv[1]).resolve())
