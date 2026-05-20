import cv2
import numpy as np

from src.models import BBox, Stamp, TextBlob
from src.state import PipelineState
from src.utils.logger import log


def detect_stamp_circles(image: np.ndarray) -> list[tuple[int, int, int]]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 5)
    h, w = gray.shape
    min_r = max(60, min(h, w) // 22)
    max_r = max(140, min(h, w) // 8)

    circles = cv2.HoughCircles(
        gray,
        cv2.HOUGH_GRADIENT,
        dp=1.5,
        minDist=int(min_r * 3.0),
        param1=120,
        param2=90,
        minRadius=min_r,
        maxRadius=max_r,
    )
    if circles is None:
        return []
    raw = [tuple(map(int, c)) for c in np.round(circles[0]).astype(int)]
    return _dedupe_circles(raw)


def _dedupe_circles(circles: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    """Remove overlapping circles — keep the larger one when two centers are close."""
    kept: list[tuple[int, int, int]] = []
    for cx, cy, r in sorted(circles, key=lambda c: -c[2]):
        overlap = False
        for kx, ky, kr in kept:
            if (cx - kx) ** 2 + (cy - ky) ** 2 < (max(r, kr) * 0.7) ** 2:
                overlap = True
                break
        if not overlap:
            kept.append((cx, cy, r))
    return kept


def _ink_density(gray: np.ndarray, cx: int, cy: int, r: int) -> float:
    """Fraction of dark pixels inside the circle. Real stamps have lots of ink (>0.10);
    grid intersections in white cells have very little (<0.03)."""
    h, w = gray.shape
    x1, y1 = max(0, cx - r), max(0, cy - r)
    x2, y2 = min(w, cx + r), min(h, cy + r)
    patch = gray[y1:y2, x1:x2]
    if patch.size == 0:
        return 0.0
    mask = np.zeros_like(patch)
    cv2.circle(mask, (cx - x1, cy - y1), r, 255, -1)
    inside = patch[mask > 0]
    if inside.size == 0:
        return 0.0
    return float(np.mean(inside < 130))


def _circle_contains_blob(cx: int, cy: int, r: int, blob: TextBlob) -> bool:
    bx, by = blob.bbox.cx, blob.bbox.cy
    return (bx - cx) ** 2 + (by - cy) ** 2 <= (r * 1.05) ** 2


def detect_stamps(image: np.ndarray, blobs: list[TextBlob]) -> list[Stamp]:
    circles = detect_stamp_circles(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    stamps: list[Stamp] = []
    used_blob_ids: set[str] = set()

    for cx, cy, r in circles:
        density = _ink_density(gray, cx, cy, r)
        if density < 0.08:
            continue
        contained = [
            b for b in blobs
            if _circle_contains_blob(cx, cy, r, b) and b.id not in used_blob_ids
        ]
        if len(contained) < 2 and density < 0.15:
            continue
        text = " ".join(b.text for b in contained)
        bbox = BBox(x1=max(0, cx - r), y1=max(0, cy - r), x2=cx + r, y2=cy + r)
        stamps.append(Stamp(bbox=bbox, text=text, blob_ids=[b.id for b in contained]))
        used_blob_ids.update(b.id for b in contained)
    return stamps


def stamps_node(state: PipelineState) -> PipelineState:
    blobs = [TextBlob(**b) for b in state["blobs"]]
    stamps = detect_stamps(state["image"], blobs)
    log.info(f"[stamps] {len(stamps)} stamps detected")
    return {"stamps": [s.model_dump() for s in stamps]}
