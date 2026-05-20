from src import config
from src.models import FieldExtraction
from src.state import PipelineState
from src.utils.logger import log


def _combine(ocr: float, llm_: float, translation_valid: bool, retry_count: int) -> float:
    base = 0.4 * ocr + 0.6 * llm_
    if not translation_valid:
        base *= 0.7
    base *= max(0.7, 1.0 - 0.10 * retry_count)
    return max(0.0, min(1.0, base))


def _status(score: float) -> str:
    if score >= config.ACCEPT_THRESHOLD:
        return "accepted"
    if score >= config.REVIEW_THRESHOLD:
        return "review"
    return "rejected"


def score_extractions(extractions: dict[str, FieldExtraction]) -> dict[str, FieldExtraction]:
    for ext in extractions.values():
        if ext.value is None:
            ext.final_confidence = 0.0
            ext.status = "rejected"
            continue
        ext.final_confidence = _combine(
            ext.ocr_confidence, ext.llm_confidence, ext.translation_valid, ext.retry_count
        )
        ext.status = _status(ext.final_confidence)
    return extractions


def confidence_node(state: PipelineState) -> PipelineState:
    extractions = {k: FieldExtraction(**v) for k, v in (state.get("field_extractions") or {}).items()}
    extractions = score_extractions(extractions)
    log.info(
        "[confidence] "
        + ", ".join(
            f"{f}={e.final_confidence:.2f}/{e.status}" for f, e in extractions.items()
        )
    )
    return {"field_extractions": {k: v.model_dump() for k, v in extractions.items()}}
