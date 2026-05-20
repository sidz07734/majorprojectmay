from src.models import BBox


def y_overlap(a: BBox, b: BBox) -> float:
    overlap = max(0, min(a.y2, b.y2) - max(a.y1, b.y1))
    return overlap / min(a.h, b.h)


def x_overlap(a: BBox, b: BBox) -> float:
    overlap = max(0, min(a.x2, b.x2) - max(a.x1, b.x1))
    return overlap / min(a.w, b.w)


def horizontal_gap(a: BBox, b: BBox) -> int:
    """Positive if b is right of a (gap), negative if overlapping."""
    return b.x1 - a.x2


def vertical_gap(a: BBox, b: BBox) -> int:
    return b.y1 - a.y2


def union_bbox(boxes: list[BBox]) -> BBox:
    return BBox(
        x1=min(b.x1 for b in boxes),
        y1=min(b.y1 for b in boxes),
        x2=max(b.x2 for b in boxes),
        y2=max(b.y2 for b in boxes),
    )


def has_kannada(text: str) -> bool:
    return any("ಀ" <= c <= "೿" for c in text)
