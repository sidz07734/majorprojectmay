from src.models import Candidate, Header, TextBlob, Zone
from src.state import PipelineState
from src.utils.geometry import x_overlap, y_overlap
from src.utils.logger import log


def _value_cell_below(
    header: Header,
    blobs_by_id: dict[str, TextBlob],
    header_ids: set[str],
) -> Candidate | None:
    """Find the value cell DIRECTLY BELOW the header — merge all blobs that:
       (a) sit below the header's bottom edge,
       (b) overlap >40% with header's x-range,
       (c) form a contiguous group (vertical gap < ~80px between consecutive blobs).
       This handles multi-line handwritten values like 'Praveen Narayan Reddy / S/o P.N. Reddy'.
    """
    h_blob = blobs_by_id.get(header.blob_id)
    if h_blob is None:
        return None
    h_box = h_blob.bbox

    candidates: list[tuple[TextBlob, int]] = []
    for b in blobs_by_id.values():
        if b.id == header.blob_id or b.id in header_ids:
            continue
        if b.bbox.y1 <= h_box.y2:
            continue
        ovl = max(0, min(b.bbox.x2, h_box.x2) - max(b.bbox.x1, h_box.x1))
        ratio = ovl / max(1, h_box.w)
        if ratio < 0.4:
            continue
        candidates.append((b, b.bbox.y1 - h_box.y2))

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[1])
    cell_blobs: list[TextBlob] = [candidates[0][0]]
    MAX_MERGE = 4
    for b, _d in candidates[1:]:
        if len(cell_blobs) >= MAX_MERGE:
            break
        # Skip blobs that are much wider than the header — they usually span multiple
        # columns (e.g., printed Kannada labels) and don't belong to this cell.
        if b.bbox.w > h_box.w * 1.6:
            break
        last = cell_blobs[-1]
        gap = b.bbox.y1 - last.bbox.y2
        prev_x_ovl = max(0, min(b.bbox.x2, last.bbox.x2) - max(b.bbox.x1, last.bbox.x1))
        prev_overlap_ratio = prev_x_ovl / max(1, min(b.bbox.w, last.bbox.w))
        if gap < 90 and prev_overlap_ratio >= 0.3:
            cell_blobs.append(b)
        else:
            break

    cell_blobs.sort(key=lambda b: (b.bbox.y1, b.bbox.x1))
    merged_text = " ".join(b.text for b in cell_blobs).strip()
    if not merged_text:
        return None
    primary_id = cell_blobs[0].id
    avg_dist = candidates[0][1]
    return Candidate(
        blob_id=primary_id,
        text=merged_text,
        distance=float(avg_dist),
        relation="cell_below(merged)",
        source_blob_ids=[b.id for b in cell_blobs],
    )


def _expand(
    header: Header,
    blobs_by_id: dict[str, TextBlob],
    graph: dict[str, list[dict]],
    header_ids: set[str],
    context_level: int,
    zone_blob_ids: set[str] | None = None,
) -> list[Candidate]:
    edges = graph.get(header.blob_id, [])
    cand_map: dict[str, Candidate] = {}

    def _add(blob_id: str, dist: float, rel: str, override_text: str | None = None) -> None:
        if blob_id in header_ids or blob_id == header.blob_id:
            return
        if blob_id not in blobs_by_id:
            return
        if blob_id in cand_map and cand_map[blob_id].distance <= dist:
            return
        cand_map[blob_id] = Candidate(
            blob_id=blob_id,
            text=override_text if override_text is not None else blobs_by_id[blob_id].text,
            distance=dist,
            relation=rel,
        )

    # PRIMARY: merged value-cell directly below the header (handles fragmented handwriting).
    # Use a synthetic key so it doesn't collide with the individual blob candidate.
    cell_cand = _value_cell_below(header, blobs_by_id, header_ids)
    if cell_cand is not None:
        cand_map[f"__cell__{cell_cand.blob_id}"] = cell_cand

    for e in edges:
        if e["relation"] in ("right_of", "below"):
            _add(e["to"], e["distance"], e["relation"])

    if context_level >= 2:
        for e in edges:
            if e["relation"] == "right_of":
                for e2 in graph.get(e["to"], []):
                    if e2["relation"] == "right_of":
                        _add(e2["to"], e["distance"] + e2["distance"], "right_of+1")
        for e in edges:
            if e["relation"] == "aligned_h" and e["distance"] < 600:
                _add(e["to"], e["distance"], "aligned_h")

    if context_level >= 3:
        for e in edges:
            if e["relation"] in ("aligned_v", "above", "left_of"):
                _add(e["to"], e["distance"] + 50, e["relation"])
        if zone_blob_ids:
            h_box = blobs_by_id[header.blob_id].bbox
            for bid in zone_blob_ids:
                if bid in cand_map or bid in header_ids or bid == header.blob_id:
                    continue
                if bid not in blobs_by_id:
                    continue
                tb = blobs_by_id[bid]
                same_row = y_overlap(h_box, tb.bbox) >= 0.4 and tb.bbox.x1 > h_box.x2
                same_col = x_overlap(h_box, tb.bbox) >= 0.3 and tb.bbox.y1 > h_box.y2
                if same_row:
                    _add(bid, float(tb.bbox.x1 - h_box.x2) + 100, "row_scan")
                elif same_col:
                    _add(bid, float(tb.bbox.y1 - h_box.y2) + 100, "col_scan")

    candidates = sorted(cand_map.values(), key=lambda c: c.distance)
    return candidates[:10]


def generate_candidates(
    headers: list[Header],
    blobs: list[TextBlob],
    graph: dict[str, list[dict]],
    zones: list[Zone],
    context_levels: dict[str, int] | None = None,
) -> dict[str, list[Candidate]]:
    blobs_by_id = {b.id: b for b in blobs}
    header_ids = {h.blob_id for h in headers}

    zone_for_blob: dict[str, str] = {}
    zone_blobs: dict[str, set[str]] = {}
    for z in zones:
        zone_blobs[z.name] = set(z.blob_ids)
        for bid in z.blob_ids:
            zone_for_blob[bid] = z.name

    out: dict[str, list[Candidate]] = {}
    for h in headers:
        lvl = (context_levels or {}).get(h.canonical_field, 1)
        zname = zone_for_blob.get(h.blob_id)
        zbids = zone_blobs.get(zname, set()) if zname else None
        out[h.canonical_field] = _expand(h, blobs_by_id, graph, header_ids, lvl, zbids)
    return out


def candidates_node(state: PipelineState) -> PipelineState:
    headers = [Header(**h) for h in state["headers"]]
    blobs = [TextBlob(**b) for b in state["blobs"]]
    zones = [Zone(**z) for z in state.get("zones", [])]
    graph = state["layout_graph"]
    context_levels = {}
    for f, ext in (state.get("field_extractions") or {}).items():
        context_levels[f] = max(1, ext.get("retry_count", 0) + 1)

    cands = generate_candidates(headers, blobs, graph, zones, context_levels)
    serial = {k: [c.model_dump() for c in v] for k, v in cands.items()}
    log.info("[candidates] " + ", ".join(f"{k}={len(v)}" for k, v in serial.items()))
    return {"candidates_per_header": serial}
