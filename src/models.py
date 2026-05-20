from typing import Optional, Literal
from pydantic import BaseModel, Field


class BBox(BaseModel):
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2

    @property
    def w(self) -> int:
        return max(1, self.x2 - self.x1)

    @property
    def h(self) -> int:
        return max(1, self.y2 - self.y1)

    @property
    def area(self) -> int:
        return self.w * self.h

    def iou(self, other: "BBox") -> float:
        ix1 = max(self.x1, other.x1)
        iy1 = max(self.y1, other.y1)
        ix2 = min(self.x2, other.x2)
        iy2 = min(self.y2, other.y2)
        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0
        inter = (ix2 - ix1) * (iy2 - iy1)
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0


class Word(BaseModel):
    text: str
    bbox: BBox
    confidence: float = 0.0
    pass_id: str = "original"


class TextBlob(BaseModel):
    id: str
    text: str
    bbox: BBox
    avg_confidence: float = 0.0


class Edge(BaseModel):
    to: str
    relation: Literal["right_of", "left_of", "below", "above", "aligned_h", "aligned_v"]
    distance: float


class Zone(BaseModel):
    name: Literal["header", "table", "footer"]
    bbox: BBox
    blob_ids: list[str] = Field(default_factory=list)


class Header(BaseModel):
    blob_id: str
    original_text: str
    canonical_field: str
    confidence: float


class Candidate(BaseModel):
    blob_id: str
    text: str
    distance: float
    relation: str
    source_blob_ids: list[str] = Field(default_factory=list)


class FieldExtraction(BaseModel):
    field: str
    header_text: str
    value: Optional[str] = None
    alternatives: list[str] = Field(default_factory=list)
    raw_kannada: Optional[str] = None
    translated: Optional[str] = None
    ocr_confidence: float = 0.0
    llm_confidence: float = 0.0
    final_confidence: float = 0.0
    translation_valid: bool = True
    status: Literal["accepted", "review", "rejected"] = "review"
    retry_count: int = 0
    reason: str = ""


class Stamp(BaseModel):
    bbox: BBox
    text: str = ""
    blob_ids: list[str] = Field(default_factory=list)


class KhataRecord(BaseModel):
    document_id: str
    image_path: str
    fields: dict[str, FieldExtraction] = Field(default_factory=dict)
    stamps: list[Stamp] = Field(default_factory=list)


# ---------- LLM structured-output models ----------

class LLMHeaderItem(BaseModel):
    id: str
    original_text: str
    field_name: str
    confidence: float


class LLMHeaderResponse(BaseModel):
    headers: list[LLMHeaderItem]


class LLMValidCandidate(BaseModel):
    text: str
    confidence: float


class LLMValidCandidatesResponse(BaseModel):
    valid_candidates: list[LLMValidCandidate]


class LLMSelectionResponse(BaseModel):
    value: Optional[str]
    alternatives: list[str]
    confidence: float
    reason: str


class LLMOCRCorrection(BaseModel):
    best: str
    alternatives: list[str]
    confidence: float


class LLMTranslationValidation(BaseModel):
    is_valid: bool
    confidence: float
    reason: str


class LLMRetryDecision(BaseModel):
    action: Literal["retry", "accept"]
    next_context_level: int
    reason: str


# ---------- Simplified extractor models ----------

class FieldMatch(BaseModel):
    canonical_field: str
    value: str
    confidence: float


class CanonicalMappingResponse(BaseModel):
    matches: list[FieldMatch]
