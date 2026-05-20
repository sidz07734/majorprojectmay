"""Simplified Khata extraction pipeline.

Flow: image → CLAHE → OCR (once) → cell detection → header/value pairing
      → single LLM call for canonical mapping → JSON output.

Falls back to blob-row detection when cell borders are not visible.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from src import config
from src.models import CanonicalMappingResponse, FieldExtraction, Word
from src.ocr.preprocess import apply_clahe, encode_png
from src.ocr.vision import detect_words
from src.llm.client import parse
from src.llm.prompts import CANONICAL_MAPPING_PROMPT, CANONICAL_MAPPING_SYSTEM
from src.utils.logger import log


@dataclass
class Cell:
    id: str
    x1: int
    y1: int
    x2: int
    y2: int
    row: int
    col: int
    text: str = ""
    ocr_confidence: float = 0.0


# ---------------------------------------------------------------------------
# Cell detection (ported from combOG.py)
# ---------------------------------------------------------------------------

def detect_cells(image: np.ndarray) -> list[Cell]:
    """Contour-based cell detection. Returns cells organized into a grid."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = np.ones((2, 2), np.uint8)
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(cleaned, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    candidates: list[tuple[int, int, int, int, int]] = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        if not (500 < area < 80_000):
            continue
        aspect = w / h if h > 0 else 0
        if not (0.2 < aspect < 15):
            continue
        if cv2.contourArea(contour) < area * 0.5:
            continue
        candidates.append((x, y, x + w, y + h, area))

    candidates.sort(key=lambda c: c[4], reverse=True)

    filtered: list[tuple[int, int, int, int]] = []
    for x1, y1, x2, y2, area in candidates:
        overlaps = False
        for ex1, ey1, ex2, ey2 in filtered:
            ox = max(0, min(x2, ex2) - max(x1, ex1))
            oy = max(0, min(y2, ey2) - max(y1, ey1))
            if ox * oy > (x2 - x1) * (y2 - y1) * 0.25:
                overlaps = True
                break
        if not overlaps:
            filtered.append((x1, y1, x2, y2))

    return _organize_grid(_fill_gaps(filtered[:60]))


def _fill_gaps(
    cells: list[tuple[int, int, int, int]],
) -> list[tuple[int, int, int, int]]:
    if len(cells) < 10:
        return cells

    sorted_cells = sorted(cells, key=lambda c: (c[1], c[0]))
    rows: list[list[tuple[int, int, int, int]]] = []
    cur_row = [sorted_cells[0]]
    row_y = sorted_cells[0][1]

    for cell in sorted_cells[1:]:
        if abs(cell[1] - row_y) < 35:
            cur_row.append(cell)
        else:
            rows.append(sorted(cur_row, key=lambda c: c[0]))
            cur_row = [cell]
            row_y = cell[1]
    if cur_row:
        rows.append(sorted(cur_row, key=lambda c: c[0]))

    extra: list[tuple[int, int, int, int]] = []
    for row in rows:
        if len(row) < 3:
            continue
        for i in range(len(row) - 1):
            cur, nxt = row[i], row[i + 1]
            gap = nxt[0] - cur[2]
            avg_w = ((cur[2] - cur[0]) + (nxt[2] - nxt[0])) / 2
            if 0.8 * avg_w < gap < 2.0 * avg_w:
                nx1, nx2 = cur[2] + 5, nxt[0] - 5
                if nx2 > nx1 + 20:
                    extra.append((nx1, cur[1], nx2, cur[3]))

    return cells + extra


def _organize_grid(cells: list[tuple[int, int, int, int]]) -> list[Cell]:
    if not cells:
        return []

    sorted_cells = sorted(cells, key=lambda c: (c[1], c[0]))
    rows: list[list[tuple[int, int, int, int]]] = []
    cur_row = [sorted_cells[0]]
    row_y = sorted_cells[0][1]

    for cell in sorted_cells[1:]:
        if abs(cell[1] - row_y) < 30:
            cur_row.append(cell)
        else:
            rows.append(sorted(cur_row, key=lambda c: c[0]))
            cur_row = [cell]
            row_y = cell[1]
    if cur_row:
        rows.append(sorted(cur_row, key=lambda c: c[0]))

    result: list[Cell] = []
    for r_idx, row in enumerate(rows):
        for c_idx, (x1, y1, x2, y2) in enumerate(row):
            result.append(
                Cell(id=f"r{r_idx}_c{c_idx}", x1=x1, y1=y1, x2=x2, y2=y2,
                     row=r_idx, col=c_idx)
            )
    return result


# ---------------------------------------------------------------------------
# Word → cell assignment
# ---------------------------------------------------------------------------

def _assign_words_to_cells(cells: list[Cell], words: list[Word]) -> list[Cell]:
    for cell in cells:
        cell_words = [
            w for w in words
            if cell.x1 <= w.bbox.cx <= cell.x2 and cell.y1 <= w.bbox.cy <= cell.y2
        ]
        cell_words.sort(key=lambda w: (w.bbox.cy, w.bbox.cx))
        cell.text = " ".join(w.text for w in cell_words).strip()
        if cell_words:
            cell.ocr_confidence = sum(w.confidence for w in cell_words) / len(cell_words)
    return cells


# ---------------------------------------------------------------------------
# Header detection and pairing
# ---------------------------------------------------------------------------

def _is_label(text: str) -> bool:
    """True if text looks like a field label rather than a value."""
    if not text or len(text) < 2:
        return False
    # Google Vision splits "(", ",", "." into separate tokens. Drop those before counting
    # so headers like "ನಿವೇಶನದ ಅಳತೆ ( ಅಡಿ , ಮೀ . )" still register as ~3-word labels.
    words = [w for w in text.split() if not (len(w) == 1 and not w.isalnum())]
    if not (1 <= len(words) <= 8):
        return False
    if len(text) > 80:
        return False
    # Pure numeric strings are values, not labels
    stripped = text
    for ch in " .,/-()":
        stripped = stripped.replace(ch, "")
    if stripped.isdigit():
        return False
    return True


def _pair_headers_from_cells(cells: list[Cell]) -> list[tuple[str, str, float]]:
    """For each header-like cell, pair with the cell below that overlaps its x-range most.

    Uses spatial x-overlap instead of column-index lookup so layouts where rows have
    different cell counts (e.g. tall multi-line address cells offsetting the grid) still
    pair the dimensions header with its value cell directly below.
    """
    pairs: list[tuple[str, str, float]] = []
    seen: set[str] = set()

    by_row: dict[int, list[Cell]] = {}
    for c in cells:
        by_row.setdefault(c.row, []).append(c)

    for header in cells:
        if not _is_label(header.text):
            continue
        key = header.text.strip().lower()
        if key in seen:
            continue

        h_w = max(1, header.x2 - header.x1)
        best_value: Cell | None = None
        best_overlap = 0.0
        # Try the immediately next row first; fall back to row+2 (handles empty separator rows).
        for next_row in (header.row + 1, header.row + 2):
            for cand in by_row.get(next_row, []):
                if not cand.text or "no text found" in cand.text.lower():
                    continue
                overlap_x = max(0, min(header.x2, cand.x2) - max(header.x1, cand.x1))
                ratio = overlap_x / h_w
                if ratio > best_overlap:
                    best_overlap = ratio
                    best_value = cand
            if best_value:
                break

        if best_value and best_overlap >= 0.3:
            seen.add(key)
            conf = (header.ocr_confidence + best_value.ocr_confidence) / 2
            pairs.append((header.text.strip(), best_value.text.strip(), conf))

    return pairs


def _pair_headers_from_blobs(words: list[Word]) -> list[tuple[str, str, float]]:
    """Fallback: group words into rows, then pair header blobs with the value below."""
    if not words:
        return []

    # Group words into horizontal rows by y-center
    rows: list[list[Word]] = []
    for w in sorted(words, key=lambda w: w.bbox.cy):
        placed = False
        for row in rows:
            if abs(w.bbox.cy - row[0].bbox.cy) <= 20:
                row.append(w)
                placed = True
                break
        if not placed:
            rows.append([w])
    for row in rows:
        row.sort(key=lambda w: w.bbox.cx)

    def to_blobs(row: list[Word]) -> list[tuple[str, int, int, float]]:
        """Merge adjacent words in a row into phrase blobs. Returns (text, x1, x2, conf)."""
        if not row:
            return []
        blobs: list[tuple[str, int, int, float]] = []
        cur: list[Word] = [row[0]]
        for w in row[1:]:
            gap = w.bbox.x1 - cur[-1].bbox.x2
            avg_w = sum(cw.bbox.w for cw in cur) / len(cur)
            if gap < avg_w * 2.5:
                cur.append(w)
            else:
                text = " ".join(cw.text for cw in cur)
                conf = sum(cw.confidence for cw in cur) / len(cur)
                blobs.append((text, cur[0].bbox.x1, cur[-1].bbox.x2, conf))
                cur = [w]
        text = " ".join(cw.text for cw in cur)
        conf = sum(cw.confidence for cw in cur) / len(cur)
        blobs.append((text, cur[0].bbox.x1, cur[-1].bbox.x2, conf))
        return blobs

    pairs: list[tuple[str, str, float]] = []
    seen: set[str] = set()

    for i, row in enumerate(rows[:-1]):
        header_blobs = to_blobs(row)
        value_blobs = to_blobs(rows[i + 1])

        for h_text, h_x1, h_x2, h_conf in header_blobs:
            if not _is_label(h_text) or h_text.lower() in seen:
                continue
            h_width = max(1, h_x2 - h_x1)

            best_text, best_conf, best_overlap = "", 0.0, 0.0
            for v_text, v_x1, v_x2, v_conf in value_blobs:
                overlap = max(0, min(h_x2, v_x2) - max(h_x1, v_x1))
                ratio = overlap / h_width
                if ratio > best_overlap:
                    best_overlap = ratio
                    best_text = v_text
                    best_conf = v_conf

            if best_overlap >= 0.3 and best_text:
                seen.add(h_text.lower())
                pairs.append((h_text.strip(), best_text.strip(), (h_conf + best_conf) / 2))

    return pairs


# ---------------------------------------------------------------------------
# Canonical field mapping (single LLM call)
# ---------------------------------------------------------------------------

def map_to_canonical(pairs: list[tuple[str, str, float]]) -> dict[str, FieldExtraction]:
    """Map raw (header, value) pairs to canonical field names via one LLM call."""
    if not pairs:
        return {}

    log.info("Pairs sent to LLM:")
    for h, v, c in pairs:
        log.info(f"  {h!r:50s} → {v!r}")

    field_list = ", ".join(config.KNOWN_FIELDS.keys())
    pairs_text = "\n".join(f"- Header: {h!r} | Value: {v!r}" for h, v, _ in pairs)

    response: CanonicalMappingResponse = parse(
        model=config.MAPPING_MODEL,
        system=CANONICAL_MAPPING_SYSTEM,
        user=CANONICAL_MAPPING_PROMPT.format(field_list=field_list, pairs=pairs_text),
        schema=CanonicalMappingResponse,
    )

    value_to_ocr_conf: dict[str, float] = {v: c for _, v, c in pairs}
    value_to_header: dict[str, str] = {v: h for h, v, _ in pairs}

    result: dict[str, FieldExtraction] = {}
    for match in response.matches:
        if match.canonical_field not in config.KNOWN_FIELDS:
            continue
        if match.canonical_field in result:
            continue
        ocr_conf = value_to_ocr_conf.get(match.value, 0.0)
        status = (
            "accepted" if match.confidence >= config.ACCEPT_THRESHOLD
            else "review" if match.confidence >= config.REVIEW_THRESHOLD
            else "rejected"
        )
        result[match.canonical_field] = FieldExtraction(
            field=match.canonical_field,
            header_text=value_to_header.get(match.value, ""),
            value=match.value,
            ocr_confidence=ocr_conf,
            llm_confidence=match.confidence,
            final_confidence=match.confidence,
            status=status,
        )
    return result


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def _dump_cells_diagnostic(image: np.ndarray, cells: list[Cell], image_path: str) -> None:
    """Write data/output/<stem>_cells.json + viz_cells.png for offline inspection."""
    import json
    from pathlib import Path

    stem = Path(image_path).stem
    out_dir = Path("data/output") / f"{stem}_diag"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = [
        {
            "id": c.id, "row": c.row, "col": c.col,
            "x1": c.x1, "y1": c.y1, "x2": c.x2, "y2": c.y2,
            "text": c.text, "ocr_conf": round(c.ocr_confidence, 3),
        }
        for c in cells
    ]
    (out_dir / "cells.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    viz = image.copy()
    for c in cells:
        colour = (0, 200, 0) if c.text else (0, 0, 200)
        cv2.rectangle(viz, (c.x1, c.y1), (c.x2, c.y2), colour, 2)
        label = f"r{c.row}c{c.col}"
        cv2.putText(viz, label, (c.x1 + 4, c.y1 + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 0, 0), 1)
    cv2.imwrite(str(out_dir / "viz_cells.png"), viz)
    log.info(f"[diag] cells dumped → {out_dir}/cells.json")
    log.info(f"[diag] cell viz    → {out_dir}/viz_cells.png")


def extract(image_path: str) -> dict[str, FieldExtraction]:
    """Full pipeline: image path → canonical field extractions."""
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Cannot load image: {image_path}")

    enhanced = apply_clahe(image)
    image_bytes = encode_png(enhanced)

    log.info("Running OCR on full image...")
    words = detect_words(image_bytes)
    log.info(f"OCR returned {len(words)} words")

    cells = detect_cells(enhanced)
    log.info(f"Detected {len(cells)} cells")

    if len(cells) >= config.MIN_CELLS:
        cells = _assign_words_to_cells(cells, words)
        _dump_cells_diagnostic(enhanced, cells, image_path)
        pairs = _pair_headers_from_cells(cells)
        log.info(f"Cell-based pairing: {len(pairs)} pairs")
    else:
        log.info("Falling back to blob-row detection")
        pairs = _pair_headers_from_blobs(words)
        log.info(f"Blob-based pairing: {len(pairs)} pairs")

    if not pairs:
        log.warning("No header-value pairs found")
        return {}

    return map_to_canonical(pairs)
