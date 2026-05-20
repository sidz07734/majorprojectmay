# Intelligent Khata Extraction — Agent Instructions

## Project Purpose
LangGraph pipeline that extracts structured fields from noisy, handwritten Kannada+English Indian property documents (Khata records) into a `KhataRecord` JSON and a MySQL row.

## Repo Layout
All source lives one level deeper than the workspace root:
```
IntelligentKhataExtraction/   ← actual project root (cd here to run)
  main.py                     ← entry point
  src/
    config.py                 ← ALL thresholds + env keys + KNOWN_FIELDS
    models.py                 ← Pydantic models (BBox, Word, TextBlob, Header, FieldExtraction, …)
    state.py                  ← PipelineState TypedDict
    pipeline/                 ← one file per LangGraph node
    llm/prompts.py            ← ALL prompt strings live here (edit prompts here, not in nodes)
    db/registry.py            ← SchemaRegistry: file-based label→canonical cache
  data/
    schema_registry.json      ← accumulated label↔canonical_field mappings (persisted across runs)
    output/<doc_id>/          ← per-run debug artifacts (blobs, headers, candidates, khata_record)
```

## Setup & Run
```bash
cd IntelligentKhataExtraction
python -m venv .venv && source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -e .

# .env required keys:
# OPENAI_API_KEY=...
# GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account.json
# MYSQL_HOST / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE

python scripts/init_db.py          # one-time DB init
python main.py data/input/foo.png  # run pipeline
```

## Pipeline (node execution order)
```
ocr → blobs → layout_graph → zones → headers → candidates → mapping
  → validation → confidence → [retry_planner → candidates]* → stamps → persist
```
| Node | File | What it does |
|------|------|--------------|
| `ocr` | `pipeline/ocr_node.py` | Google Vision 2-pass (original + CLAHE), merges by IoU |
| `blobs` | `pipeline/blobs_node.py` | Groups words → TextBlobs by y-proximity + x-gap |
| `layout_graph` | `pipeline/graph_node.py` | Spatial adjacency (right_of, below, aligned_h/v) |
| `zones` | `pipeline/zones_node.py` | HoughLinesP → header/table/footer zones |
| `headers` | `pipeline/headers_node.py` | Heuristic filter → registry lookup → LLM canonical mapping |
| `candidates` | `pipeline/candidates_node.py` | Graph traversal + merged cell-below per header |
| `mapping` | `pipeline/mapping_node.py` | LLM value selection + optional OCR correction |
| `validation` | `pipeline/validation_node.py` | Google Translate + LLM translation check |
| `confidence` | `pipeline/confidence_node.py` | `0.4*ocr + 0.6*llm`, penalise invalid translation |
| `retry_planner` | `pipeline/retry_node.py` | Bump context_level on low-confidence fields |
| `stamps` | `pipeline/stamps_node.py` | HoughCircles stamp detection |
| `persist` | `pipeline/persist_node.py` | Write to MySQL + save JSON artifacts |

## Key Constants (src/config.py)
| Name | Default | Meaning |
|------|---------|---------|
| `ACCEPT_THRESHOLD` | 0.80 | `final_confidence` ≥ this → `"accepted"` |
| `REVIEW_THRESHOLD` | 0.50 | else if ≥ this → `"review"` |
| `MAX_RETRIES` | 2 | Max retry loop iterations |
| `NEIGHBOR_MAX_DIST` | 400 | Max pixel distance for graph edges |
| `HEADER_MODEL` / `MAPPING_MODEL` | `gpt-4o-mini` | Override in .env for stronger models |
| `KNOWN_FIELDS` | 18 fields | Canonical field names + MySQL types |

## Header Detection — How It Works
1. **Heuristic score** (`_heuristic_score`): has-Kannada (+0.4), ends with colon (+0.25), 1-5 words (+0.2), registry hit (+0.5). Threshold: 0.35.
2. **Zone filter**: only blobs assigned to `header` or `table` zones qualify.
3. **Registry shortcut**: if `SchemaRegistry.lookup(label)` returns a field (confidence ≥ 0.7 in registry), skip LLM.
4. **LLM fallback**: remaining blobs sent as JSON to `HEADER_DETECTION_PROMPT` → `LLMHeaderResponse`.
5. **Dedup**: keep highest-confidence mapping per canonical field.

## Candidate Generation — How It Works
- **Primary**: `_value_cell_below` merges up to 4 blobs directly below the header (x-overlap ≥ 40%, y-gap < 90px).
- **Context levels** (expand on retry):
  - Level 1: `right_of`, `below` graph edges
  - Level 2: + 2-hop right, `aligned_h` within 600px
  - Level 3: + `aligned_v`, `above`, `left_of`, zone row/col scan

## Conventions
- All LLM calls go through `src/llm/client.py:parse()` — structured outputs, temperature=0.
- Prompts are **only** in `src/llm/prompts.py`. Never embed prompt strings in node files.
- Nodes receive and return plain dicts (Pydantic models serialized via `.model_dump()`).
- `has_kannada(text)` in `src/utils/geometry.py` detects Kannada Unicode (U+0C80–U+0CFF).
- `SchemaRegistry` is the single source of truth for learned label→field mappings. Saved after every `headers_node` call.
- Debug artifacts for each run: `data/output/<doc_id>/{blobs,headers,candidates,zones,layout_graph,khata_record}.json`

## Known Pitfalls
- **Zone detection fragility**: if `HoughLinesP` finds no horizontal lines, falls back to 10%-90% of image height. `_heuristic_filter` now falls back to scanning all blobs (threshold 0.55) when fewer than 3 zone-filtered blobs are found. Check `data/output/*/zones.json` to diagnose misses.
- **Ambiguous short headers**: "ಹೆಸರು" (just "name") maps to `owner_name` but visually could be `father_name`. The LLM disambiguates via position, but the registry may lock in a wrong mapping. Delete `data/schema_registry.json` to reset learned mappings.
- **Encoding**: source files are UTF-8 with Kannada literals. Windows terminals may display them garbled — this is display-only; the code and data are correct.
- ~~**`ocr_confidence = 0.0` for merged candidates**~~: fixed — `Candidate.source_blob_ids` now tracks constituent blobs; OCR confidence is averaged from them.
- ~~**`translation_valid = False` penalty for bilingual names**~~: fixed — `owner_name` and `father_name` skip translation validation; `translated == value` (proper noun passthrough) is no longer treated as invalid.
