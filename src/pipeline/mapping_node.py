import json

from src import config
from src.llm import client as llm
from src.llm.prompts import (
    GLOBAL_RULES,
    OCR_CORRECTION_PROMPT,
    VALUE_SELECTION_PROMPT,
)
from src.models import (
    Candidate,
    FieldExtraction,
    Header,
    LLMOCRCorrection,
    LLMSelectionResponse,
    TextBlob,
)
from src.state import PipelineState
from src.utils.geometry import has_kannada
from src.utils.logger import log


def _select_value(field: str, header_text: str, candidates: list[Candidate], blobs_by_id: dict[str, TextBlob]) -> LLMSelectionResponse:
    payload = [
        {
            "text": c.text,
            "ocr_confidence": round(blobs_by_id[c.blob_id].avg_confidence, 3) if c.blob_id in blobs_by_id else 0.0,
            "spatial_distance": int(c.distance),
            "relation_to_header": c.relation,
        }
        for c in candidates
    ]
    prompt = VALUE_SELECTION_PROMPT.format(
        field=field,
        header_text=header_text,
        candidates_json=json.dumps(payload, ensure_ascii=False, indent=2),
    )
    return llm.parse(
        model=config.MAPPING_MODEL,
        system=GLOBAL_RULES,
        user=prompt,
        schema=LLMSelectionResponse,
    )


def _ocr_correct(field: str, raw_candidates: list[str]) -> LLMOCRCorrection | None:
    if not raw_candidates:
        return None
    prompt = OCR_CORRECTION_PROMPT.format(
        field=field,
        candidates_json=json.dumps(raw_candidates, ensure_ascii=False),
    )
    try:
        return llm.parse(
            model=config.MAPPING_MODEL,
            system=GLOBAL_RULES,
            user=prompt,
            schema=LLMOCRCorrection,
        )
    except Exception as e:
        log.warning(f"[mapping] OCR correction failed for {field}: {e}")
        return None


def map_fields(
    headers: list[Header],
    candidates_per_header: dict[str, list[Candidate]],
    blobs: list[TextBlob],
) -> dict[str, FieldExtraction]:
    blobs_by_id = {b.id: b for b in blobs}
    header_by_field = {h.canonical_field: h for h in headers}

    out: dict[str, FieldExtraction] = {}
    for field, cands in candidates_per_header.items():
        if not cands:
            out[field] = FieldExtraction(
                field=field,
                header_text=header_by_field[field].original_text if field in header_by_field else "",
                value=None,
                final_confidence=0.0,
                status="rejected",
                reason="no candidates",
            )
            continue

        header = header_by_field.get(field)
        header_text = header.original_text if header else ""

        # Fast path: if the merged cell directly below the header has high OCR
        # confidence, trust it without an LLM round-trip.
        cell_cand = next((c for c in cands if c.relation == "cell_below(merged)" and c.source_blob_ids), None)
        if cell_cand:
            src_blobs = [blobs_by_id[bid] for bid in cell_cand.source_blob_ids if bid in blobs_by_id]
            if src_blobs:
                fast_ocr = sum(b.avg_confidence for b in src_blobs) / len(src_blobs)
                if fast_ocr >= config.ACCEPT_THRESHOLD and not cell_cand.text.strip().endswith((":", "\uff1a")):
                    raw_kn = cell_cand.text if has_kannada(cell_cand.text) else None
                    out[field] = FieldExtraction(
                        field=field,
                        header_text=header_text,
                        value=cell_cand.text,
                        ocr_confidence=fast_ocr,
                        llm_confidence=fast_ocr,
                        final_confidence=fast_ocr,
                        raw_kannada=raw_kn,
                        status="review",
                        reason="high-confidence cell_below; LLM skipped",
                    )
                    log.info(f"[mapping] {field}: fast-path conf={fast_ocr:.2f}")
                    continue

        try:
            sel = _select_value(field, header_text, cands, blobs_by_id)
        except Exception as e:
            log.error(f"[mapping] selection failed for {field}: {e}")
            out[field] = FieldExtraction(
                field=field,
                header_text=header_text,
                value=None,
                final_confidence=0.0,
                status="rejected",
                reason=f"llm error: {e}",
            )
            continue

        # Treat literal "null"/"none"/"n/a" strings as None
        if sel.value and sel.value.strip().lower() in {"null", "none", "n/a", "na", ""}:
            sel.value = None

        # Optional OCR correction if the value is short and looks garbled
        corrected_value = sel.value
        if sel.value and len(sel.value) <= 6 and sel.confidence < 0.7:
            correction = _ocr_correct(field, [sel.value] + sel.alternatives[:2])
            if correction and correction.confidence > sel.confidence:
                corrected_value = correction.best
                sel.alternatives = correction.alternatives or sel.alternatives

        ocr_conf = 0.0
        chosen_blob = next((b for b in blobs if b.text == sel.value), None) if sel.value else None
        if chosen_blob:
            ocr_conf = chosen_blob.avg_confidence
        elif sel.value:
            # Merged candidate: recover OCR confidence from source blobs
            matched_cand = next((c for c in cands if c.text == sel.value and c.source_blob_ids), None)
            if matched_cand:
                src_blobs = [blobs_by_id[bid] for bid in matched_cand.source_blob_ids if bid in blobs_by_id]
                if src_blobs:
                    ocr_conf = sum(b.avg_confidence for b in src_blobs) / len(src_blobs)

        raw_kn = corrected_value if corrected_value and has_kannada(corrected_value) else None

        out[field] = FieldExtraction(
            field=field,
            header_text=header_text,
            value=corrected_value,
            alternatives=sel.alternatives,
            raw_kannada=raw_kn,
            ocr_confidence=ocr_conf,
            llm_confidence=sel.confidence,
            final_confidence=sel.confidence,  # confidence node will recompute
            status="review",
            reason=sel.reason,
        )
    return out


def mapping_node(state: PipelineState) -> PipelineState:
    headers = [Header(**h) for h in state["headers"]]
    cands_raw = state["candidates_per_header"]
    cands = {k: [Candidate(**c) for c in v] for k, v in cands_raw.items()}
    blobs = [TextBlob(**b) for b in state["blobs"]]

    prev = state.get("field_extractions") or {}

    extractions = map_fields(headers, cands, blobs)
    # preserve retry_count across iterations
    for f, ext in extractions.items():
        if f in prev:
            ext.retry_count = prev[f].get("retry_count", 0)

    log.info(f"[mapping] mapped {len(extractions)} fields")
    return {"field_extractions": {k: v.model_dump() for k, v in extractions.items()}}
