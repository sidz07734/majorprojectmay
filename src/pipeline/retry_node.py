from src import config
from src.models import FieldExtraction
from src.state import PipelineState
from src.utils.logger import log


def _needs_retry(ext: FieldExtraction) -> bool:
    if ext.retry_count >= config.MAX_RETRIES:
        return False
    # value=None means the LLM couldn't pick from current candidates → widen search
    if ext.value is None:
        return True
    return ext.final_confidence < 0.6


def retry_planner_node(state: PipelineState) -> PipelineState:
    """Bump retry_count on low-confidence fields so the next candidate pass widens context."""
    extractions = {k: FieldExtraction(**v) for k, v in (state.get("field_extractions") or {}).items()}
    bumped: list[str] = []
    for f, ext in extractions.items():
        if _needs_retry(ext):
            ext.retry_count += 1
            bumped.append(f)
    if bumped:
        log.info(f"[retry] bumping retry_count for {bumped}")
    return {
        "field_extractions": {k: v.model_dump() for k, v in extractions.items()},
        "iteration": state.get("iteration", 0) + 1,
    }


def retry_router(state: PipelineState) -> str:
    extractions = {k: FieldExtraction(**v) for k, v in (state.get("field_extractions") or {}).items()}
    iteration = state.get("iteration", 0)
    if iteration >= config.MAX_RETRIES:
        return "continue"
    if any(_needs_retry(e) for e in extractions.values()):
        return "retry"
    return "continue"
