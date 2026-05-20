from langgraph.graph import END, START, StateGraph

from src.pipeline.blobs_node import blobs_node
from src.pipeline.candidates_node import candidates_node
from src.pipeline.confidence_node import confidence_node
from src.pipeline.graph_node import graph_node
from src.pipeline.headers_node import headers_node
from src.pipeline.mapping_node import mapping_node
from src.pipeline.ocr_node import ocr_node
from src.pipeline.persist_node import persist_node
from src.pipeline.retry_node import retry_planner_node, retry_router
from src.pipeline.stamps_node import stamps_node
from src.pipeline.validation_node import validation_node
from src.pipeline.zones_node import zones_node
from src.state import PipelineState


def build_graph():
    g = StateGraph(PipelineState)

    g.add_node("ocr", ocr_node)
    g.add_node("blobs", blobs_node)
    g.add_node("layout_graph", graph_node)
    g.add_node("zones", zones_node)
    g.add_node("headers", headers_node)
    g.add_node("candidates", candidates_node)
    g.add_node("mapping", mapping_node)
    g.add_node("validation", validation_node)
    g.add_node("confidence", confidence_node)
    g.add_node("retry_planner", retry_planner_node)
    g.add_node("stamps", stamps_node)
    g.add_node("persist", persist_node)

    g.add_edge(START, "ocr")
    g.add_edge("ocr", "blobs")
    g.add_edge("blobs", "layout_graph")
    g.add_edge("layout_graph", "zones")
    g.add_edge("zones", "headers")
    g.add_edge("headers", "candidates")
    g.add_edge("candidates", "mapping")
    g.add_edge("mapping", "validation")
    g.add_edge("validation", "confidence")

    g.add_conditional_edges(
        "confidence",
        retry_router,
        {"retry": "retry_planner", "continue": "stamps"},
    )
    g.add_edge("retry_planner", "candidates")
    g.add_edge("stamps", "persist")
    g.add_edge("persist", END)

    return g.compile()


app = build_graph()
