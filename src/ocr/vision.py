from google.cloud import vision

from src.models import BBox, Word


_client: vision.ImageAnnotatorClient | None = None


def get_client() -> vision.ImageAnnotatorClient:
    global _client
    if _client is None:
        _client = vision.ImageAnnotatorClient()
    return _client


def detect_words(image_bytes: bytes, pass_id: str = "original") -> list[Word]:
    client = get_client()
    image = vision.Image(content=image_bytes)
    ctx = vision.ImageContext(language_hints=["kn", "en"])
    response = client.document_text_detection(image=image, image_context=ctx)

    if response.error.message:
        raise RuntimeError(f"Vision API error: {response.error.message}")

    words: list[Word] = []
    fta = response.full_text_annotation
    if not fta or not fta.pages:
        return words

    for page in fta.pages:
        for block in page.blocks:
            for para in block.paragraphs:
                for w in para.words:
                    text = "".join(s.text for s in w.symbols).strip()
                    if not text:
                        continue
                    verts = w.bounding_box.vertices
                    xs = [v.x for v in verts]
                    ys = [v.y for v in verts]
                    bbox = BBox(x1=min(xs), y1=min(ys), x2=max(xs), y2=max(ys))
                    words.append(
                        Word(
                            text=text,
                            bbox=bbox,
                            confidence=float(w.confidence) if w.confidence else 0.0,
                            pass_id=pass_id,
                        )
                    )
    return words


def merge_word_passes(passes: list[list[Word]], iou_threshold: float = 0.6) -> list[Word]:
    """Combine words from multiple OCR passes; dedupe by bbox IoU."""
    merged: list[Word] = []
    for words in passes:
        for w in words:
            duplicate = False
            for m in merged:
                if w.bbox.iou(m.bbox) >= iou_threshold:
                    duplicate = True
                    if w.confidence > m.confidence:
                        idx = merged.index(m)
                        merged[idx] = w
                    break
            if not duplicate:
                merged.append(w)
    merged.sort(key=lambda w: (w.bbox.cy, w.bbox.x1))
    return merged
