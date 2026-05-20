import cv2
import numpy as np

from src import config
from src.models import BBox, TextBlob, Zone
from src.state import PipelineState
from src.utils.logger import log


def _detect_horizontal_lines(image: np.ndarray) -> list[int]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    h, w = binary.shape
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(20, w // 30), 1))
    horizontal_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horizontal_kernel, iterations=2)

    min_len = int(w * config.ZONE_LINE_MIN_LEN_RATIO)
    lines = cv2.HoughLinesP(
        horizontal_lines, 1, np.pi / 180, threshold=80,
        minLineLength=min_len, maxLineGap=20,
    )

    ys: list[int] = []
    if lines is not None:
        for ln in lines:
            x1, y1, x2, y2 = ln[0]
            if abs(y2 - y1) <= 4:
                ys.append((y1 + y2) // 2)

    ys.sort()
    clustered: list[int] = []
    for y in ys:
        if not clustered or y - clustered[-1] > 15:
            clustered.append(y)
    return clustered


def segment_zones(image: np.ndarray, blobs: list[TextBlob]) -> list[Zone]:
    h, w = image.shape[:2]
    line_ys = _detect_horizontal_lines(image)

    if len(line_ys) >= 2:
        table_top = line_ys[0]
        table_bottom = line_ys[-1]
    elif len(line_ys) == 1:
        table_top = line_ys[0]
        table_bottom = int(h * 0.9)
    else:
        table_top = int(h * 0.10)
        table_bottom = int(h * 0.90)

    if table_top >= table_bottom - 20:
        table_top = int(h * 0.10)
        table_bottom = int(h * 0.90)

    zones = [
        Zone(name="header", bbox=BBox(x1=0, y1=0, x2=w, y2=table_top)),
        Zone(name="table", bbox=BBox(x1=0, y1=table_top, x2=w, y2=table_bottom)),
        Zone(name="footer", bbox=BBox(x1=0, y1=table_bottom, x2=w, y2=h)),
    ]

    for blob in blobs:
        for z in zones:
            if z.bbox.y1 <= blob.bbox.cy <= z.bbox.y2:
                z.blob_ids.append(blob.id)
                break
    return zones


def zones_node(state: PipelineState) -> PipelineState:
    blobs = [TextBlob(**b) for b in state["blobs"]]
    zones = segment_zones(state["image"], blobs)
    log.info(
        "[zones] header={h} table={t} footer={f}".format(
            h=len(zones[0].blob_ids), t=len(zones[1].blob_ids), f=len(zones[2].blob_ids)
        )
    )
    return {"zones": [z.model_dump() for z in zones]}
