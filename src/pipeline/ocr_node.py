import cv2

from src.ocr.preprocess import apply_clahe, encode_png
from src.ocr.vision import detect_words, merge_word_passes
from src.state import PipelineState
from src.utils.logger import log


def ocr_node(state: PipelineState) -> PipelineState:
    image_path = state["image_path"]
    log.info(f"[ocr] reading image: {image_path}")
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Could not read image at {image_path}")

    image_clahe = apply_clahe(image)

    log.info("[ocr] pass 1 — original")
    pass1 = detect_words(encode_png(image), pass_id="original")
    log.info(f"[ocr] pass 1 — {len(pass1)} words")

    log.info("[ocr] pass 2 — CLAHE")
    pass2 = detect_words(encode_png(image_clahe), pass_id="clahe")
    log.info(f"[ocr] pass 2 — {len(pass2)} words")

    merged = merge_word_passes([pass1, pass2])
    log.info(f"[ocr] merged → {len(merged)} unique words")

    return {
        "image": image,
        "image_clahe": image_clahe,
        "words": [w.model_dump() for w in merged],
    }
