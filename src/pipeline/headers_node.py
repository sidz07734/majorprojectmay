import json

from src import config
from src.db.registry import SchemaRegistry
from src.llm import client as llm
from src.llm.prompts import GLOBAL_RULES, HEADER_DETECTION_PROMPT
from src.models import Header, LLMHeaderResponse, TextBlob, Zone
from src.state import PipelineState
from src.utils.geometry import has_kannada
from src.utils.logger import log

# Common English property-document label phrases (lowercased, colon-stripped).
# Used to boost heuristic score for documents that use English headers.
_EN_HEADER_PHRASES: frozenset[str] = frozenset({
    "owner name", "owner", "name", "father name", "father's name",
    "site no", "site number", "plot no", "plot number",
    "area", "dimensions", "khata number", "khata no",
    "ward number", "ward no", "village", "taluk", "district",
    "address", "property use", "use",
    "north", "south", "east", "west",
    "registration date","prop"
})


def _heuristic_score(text: str, registry: SchemaRegistry) -> float:
    score = 0.0
    if has_kannada(text):
        score += 0.4
    stripped = text.strip().rstrip(":：").strip()
    if text.strip().endswith((":", "：")):
        score += 0.25
    n_words = len(stripped.split())
    if 1 <= n_words <= 5 and len(stripped) <= 40:
        score += 0.20
    if registry.lookup(stripped) is not None:
        score += 0.50
    if stripped.lower() in _EN_HEADER_PHRASES:
        score += 0.45
    if any(ch.isdigit() for ch in stripped) and n_words <= 1:
        score -= 0.20
    return min(score, 1.0)


def _heuristic_filter(blobs: list[TextBlob], zones: list[Zone], registry: SchemaRegistry) -> list[TextBlob]:
    table_blob_ids: set[str] = set()
    for z in zones:
        if z.name in ("header", "table"):
            table_blob_ids.update(z.blob_ids)

    candidates: list[tuple[TextBlob, float]] = []
    for b in blobs:
        if b.id not in table_blob_ids:
            continue
        s = _heuristic_score(b.text, registry)
        if s >= 0.35:
            candidates.append((b, s))

    # Fallback: if zone detection was too strict (borderless or faded doc),
    # expand to all blobs using a higher threshold to suppress noise.
    if len(candidates) < 3:
        log.warning("[headers] only %d zone-filtered candidates; expanding to all blobs", len(candidates))
        seen_ids = {b.id for b, _ in candidates}
        for b in blobs:
            if b.id in seen_ids:
                continue
            s = _heuristic_score(b.text, registry)
            if s >= 0.55:
                candidates.append((b, s))

    candidates.sort(key=lambda x: -x[1])
    return [c[0] for c in candidates]


def detect_headers(blobs: list[TextBlob], zones: list[Zone]) -> list[Header]:
    registry = SchemaRegistry()
    short_listed = _heuristic_filter(blobs, zones, registry)
    if not short_listed:
        log.warning("[headers] heuristic shortlist empty; sending all blobs to LLM")
        short_listed = blobs

    headers: list[Header] = []

    # First, take registry hits without an LLM call
    remaining: list[TextBlob] = []
    for b in short_listed:
        canonical = registry.lookup(b.text.strip().rstrip(":：").strip())
        if canonical:
            headers.append(
                Header(blob_id=b.id, original_text=b.text, canonical_field=canonical, confidence=0.95)
            )
        else:
            remaining.append(b)

    if remaining:
        max_y = max((b.bbox.y2 for b in blobs), default=1000)
        payload = {"text_blobs": [
            {"id": b.id, "text": b.text, "y_ratio": round(b.bbox.cy / max_y, 2)}
            for b in remaining
        ]}
        prompt = HEADER_DETECTION_PROMPT.format(blobs_json=json.dumps(payload, ensure_ascii=False, indent=2))
        try:
            resp = llm.parse(
                model=config.HEADER_MODEL,
                system=GLOBAL_RULES,
                user=prompt,
                schema=LLMHeaderResponse,
            )
            for item in resp.headers:
                if item.field_name and item.field_name != "unknown":
                    headers.append(
                        Header(
                            blob_id=item.id,
                            original_text=item.original_text,
                            canonical_field=item.field_name,
                            confidence=item.confidence,
                        )
                    )
                    registry.add(item.original_text, item.field_name, item.confidence)
        except Exception as e:
            log.error(f"[headers] LLM call failed: {e}")

    registry.save()
    return _dedupe_headers(headers)


def _dedupe_headers(headers: list[Header]) -> list[Header]:
    """If the same canonical_field is detected on multiple blobs, keep the highest-confidence one."""
    by_field: dict[str, Header] = {}
    for h in headers:
        existing = by_field.get(h.canonical_field)
        if existing is None or h.confidence > existing.confidence:
            by_field[h.canonical_field] = h
    return list(by_field.values())


def headers_node(state: PipelineState) -> PipelineState:
    blobs = [TextBlob(**b) for b in state["blobs"]]
    zones = [Zone(**z) for z in state["zones"]]
    headers = detect_headers(blobs, zones)
    log.info(f"[headers] detected {len(headers)} headers: {[h.canonical_field for h in headers]}")
    return {"headers": [h.model_dump() for h in headers]}
