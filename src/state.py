from typing import TypedDict, Any


class PipelineState(TypedDict, total=False):
    image_path: str
    document_id: str
    output_dir: str

    image: Any                   # np.ndarray BGR
    image_clahe: Any             # np.ndarray BGR (CLAHE-enhanced)

    words: list[dict]            # serialized Word
    blobs: list[dict]            # serialized TextBlob
    layout_graph: dict[str, list[dict]]
    zones: list[dict]            # serialized Zone

    headers: list[dict]          # serialized Header
    candidates_per_header: dict[str, list[dict]]

    field_extractions: dict[str, dict]   # canonical_field -> FieldExtraction dict

    stamps: list[dict]
    final_record: dict

    iteration: int
    errors: list[str]
