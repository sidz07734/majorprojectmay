import statistics

from src import config
from src.models import BBox, TextBlob, Word
from src.state import PipelineState
from src.utils.geometry import union_bbox
from src.utils.logger import log


def _line_group(words: list[Word]) -> list[list[Word]]:
    if not words:
        return []
    sorted_words = sorted(words, key=lambda w: w.bbox.cy)
    median_h = statistics.median(w.bbox.h for w in sorted_words)
    tol = max(8.0, median_h * config.LINE_Y_TOLERANCE_RATIO)

    lines: list[list[Word]] = [[sorted_words[0]]]
    for w in sorted_words[1:]:
        ref_cy = statistics.median(x.bbox.cy for x in lines[-1])
        if abs(w.bbox.cy - ref_cy) <= tol:
            lines[-1].append(w)
        else:
            lines.append([w])
    return lines


def _segment_line(line: list[Word], gap_threshold: float) -> list[list[Word]]:
    line.sort(key=lambda w: w.bbox.x1)
    blobs: list[list[Word]] = [[line[0]]]
    for w in line[1:]:
        prev = blobs[-1][-1]
        gap = w.bbox.x1 - prev.bbox.x2
        if gap <= gap_threshold:
            blobs[-1].append(w)
        else:
            blobs.append([w])
    return blobs


def build_blobs(words: list[Word]) -> list[TextBlob]:
    if not words:
        return []
    median_h = statistics.median(w.bbox.h for w in words)
    gap_threshold = median_h * config.BLOB_GAP_RATIO

    blobs: list[TextBlob] = []
    bid = 0
    for line in _line_group(words):
        for group in _segment_line(line, gap_threshold):
            text = " ".join(w.text for w in group).strip()
            if not text:
                continue
            bbox = union_bbox([w.bbox for w in group])
            avg_conf = sum(w.confidence for w in group) / len(group)
            blobs.append(
                TextBlob(id=f"b{bid}", text=text, bbox=bbox, avg_confidence=avg_conf)
            )
            bid += 1
    return blobs


def blobs_node(state: PipelineState) -> PipelineState:
    words = [Word(**w) for w in state["words"]]
    blobs = build_blobs(words)
    log.info(f"[blobs] {len(words)} words → {len(blobs)} blobs")
    return {"blobs": [b.model_dump() for b in blobs]}
