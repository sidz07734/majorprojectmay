from src import config
from src.models import Edge, TextBlob
from src.state import PipelineState
from src.utils.geometry import x_overlap, y_overlap
from src.utils.logger import log


def _relation(a: TextBlob, b: TextBlob) -> Edge | None:
    a_box, b_box = a.bbox, b.bbox

    yov = y_overlap(a_box, b_box)
    xov = x_overlap(a_box, b_box)

    if yov >= 0.4:
        if b_box.x1 >= a_box.x2:
            d = b_box.x1 - a_box.x2
            if d <= config.NEIGHBOR_MAX_DIST:
                return Edge(to=b.id, relation="right_of", distance=float(d))
        elif b_box.x2 <= a_box.x1:
            d = a_box.x1 - b_box.x2
            if d <= config.NEIGHBOR_MAX_DIST:
                return Edge(to=b.id, relation="left_of", distance=float(d))

    if xov >= 0.3:
        if b_box.y1 >= a_box.y2:
            d = b_box.y1 - a_box.y2
            if d <= config.NEIGHBOR_MAX_DIST:
                return Edge(to=b.id, relation="below", distance=float(d))
        elif b_box.y2 <= a_box.y1:
            d = a_box.y1 - b_box.y2
            if d <= config.NEIGHBOR_MAX_DIST:
                return Edge(to=b.id, relation="above", distance=float(d))

    if abs(a_box.cy - b_box.cy) < 8:
        return Edge(to=b.id, relation="aligned_h", distance=abs(a_box.cx - b_box.cx))
    if abs(a_box.cx - b_box.cx) < 8:
        return Edge(to=b.id, relation="aligned_v", distance=abs(a_box.cy - b_box.cy))

    return None


def build_layout_graph(blobs: list[TextBlob]) -> dict[str, list[dict]]:
    edges: dict[str, list[dict]] = {b.id: [] for b in blobs}
    for i, a in enumerate(blobs):
        for j, b in enumerate(blobs):
            if i == j:
                continue
            e = _relation(a, b)
            if e is not None:
                edges[a.id].append(e.model_dump())
    for blob_id in edges:
        edges[blob_id].sort(key=lambda e: e["distance"])
    return edges


def graph_node(state: PipelineState) -> PipelineState:
    blobs = [TextBlob(**b) for b in state["blobs"]]
    edges = build_layout_graph(blobs)
    n_edges = sum(len(v) for v in edges.values())
    log.info(f"[graph] built {n_edges} directed edges across {len(blobs)} blobs")
    return {"layout_graph": edges}
