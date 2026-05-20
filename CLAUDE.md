# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Intelligent extraction pipeline for Indian Khata property documents — handwritten Kannada+English images. The pipeline uses Google Cloud Vision (OCR), OpenCV (computer vision), and GPT-4o-mini (structured LLM outputs) orchestrated via LangGraph.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

**One-time database setup:**
```bash
python scripts/init_db.py
```

**Required `.env` keys** (see `.env.example`):
- `OPENAI_API_KEY` — GPT-4o-mini calls
- `GOOGLE_APPLICATION_CREDENTIALS` — path to GCP service account JSON (Vision + Translate APIs)
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`
- `HEADER_MODEL`, `MAPPING_MODEL` — defaults to `gpt-4o-mini`

## Running the Pipeline

```bash
python main.py /path/to/khata_image.jpg
```

Outputs clean JSON to stdout: `{"owner_name": "...", "village": "...", "dimensions": "...", ...}`

## Running the Plot Layout Extractor (2D system)

```bash
cd Khata-Digitalisation-main/2D
python app.py           # starts Flask UI at http://localhost:5000
# or directly:
python -c "from plot_core import analyze_plots_with_ocr; import json; print(json.dumps(analyze_plots_with_ocr('images/UseThis.png'), indent=2))"
```

Output saved to `Khata-Digitalisation-main/2D/plot_adjacency_data.json` and `extracted_plots/results/`.

## Cross-Validation (verify.py)

Matches a khata document against a plot layout image and cross-validates boundaries and dimensions:

```bash
# Both raw images — runs both pipelines end to end
python verify.py --khata data/input/khata.jpg --layout Khata-Digitalisation-main/2D/images/UseThis.png

# Faster: use pre-extracted layout JSON (skip re-running EasyOCR)
python verify.py --khata data/input/khata.jpg --layout-json Khata-Digitalisation-main/2D/plot_adjacency_data.json

# Both pre-extracted JSONs
python verify.py --khata-json khata_out.json --layout-json plot_adjacency_data.json

# If plot_number wasn't auto-detected
python verify.py --khata data/input/khata.jpg --layout-json plot_adjacency_data.json --plot-number 5

# Save result to file
python verify.py --khata data/input/khata.jpg --layout-json plot_adjacency_data.json --output result.json
```

Output format:
```json
{
  "plot_number": 1,
  "found_in_layout": true,
  "owner_info": { "owner_name": "...", "khata_number": "...", ... },
  "verification": {
    "boundaries": {
      "north": { "khata": 2, "layout": 2, "match": true },
      "south": { "khata": "Road", "layout": "Road", "match": true }
    },
    "dimensions": {
      "east_west": { "khata": 30, "layout": 30, "match": true }
    }
  },
  "summary": { "score": "5/6", "matched": 5, "mismatched": 0, "missing_data": 1 }
}
```

## Architecture

### 12-Node LangGraph Pipeline

```
ocr → blobs → layout_graph → zones → headers → candidates → mapping
  → validation → confidence → [retry loop] → stamps → persist
```

Each node is a separate file in `src/pipeline/`. The LangGraph `StateGraph` is built in `src/graph/workflow.py`. `PipelineState` (TypedDict in `src/state.py`) flows through all nodes.

**Retry loop**: After `confidence_node`, if any field scores < 0.50 and retries < `MAX_RETRIES` (2), the pipeline loops back to `candidates_node` with an expanded `context_level` (1→2→3) to search further in the spatial graph.

### Node Responsibilities

| Node | File | Key Role |
|------|------|----------|
| `ocr` | `ocr_node.py` | Google Vision 2-pass (original + CLAHE-enhanced); merge by IoU |
| `blobs` | `blobs_node.py` | Group words → TextBlobs by y-proximity + x-gap |
| `layout_graph` | `graph_node.py` | Spatial adjacency dict (right_of, below, aligned_h/v) |
| `zones` | `zones_node.py` | HoughLinesP → header/table/footer zone detection |
| `headers` | `headers_node.py` | Heuristic score + SchemaRegistry lookup + LLM fallback |
| `candidates` | `candidates_node.py` | Graph traversal to collect value candidates per header |
| `mapping` | `mapping_node.py` | LLM selects best candidate; optional Kannada OCR correction |
| `validation` | `validation_node.py` | Google Translate + LLM validates translation |
| `confidence` | `confidence_node.py` | Score = 0.4×ocr_conf + 0.6×llm_conf; assigns accepted/review/rejected |
| `stamps` | `stamps_node.py` | HoughCircles detects circular stamps |
| `persist` | `persist_node.py` | MySQL insert + JSON artifact export |

### Key Design Rules

1. **All LLM prompts live in `src/llm/prompts.py`** — never inline prompts in node files.
2. **Structured LLM outputs** use Pydantic schemas via OpenAI beta API (`client.parse()` in `src/llm/client.py`).
3. **SchemaRegistry** (`src/db/registry.py`) caches `original_label → canonical_field` mappings in `data/schema_registry.json`. Lookups with confidence ≥ 0.7 skip the LLM entirely.
4. **18 canonical fields** are defined in `config.KNOWN_FIELDS` (owner_name, father_name, khata_number, ward_number, site_number, plot_number, area, dimensions, north/south/east/west boundaries, registration_date, village, district, taluk, address, property_use).
5. **Zone detection fails gracefully** — if HoughLinesP finds no lines, all blobs are used with a stricter heuristic threshold (0.55 vs 0.35).
6. **Database schema is idempotent** — `ensure_known_columns()` adds any missing columns from `KNOWN_FIELDS` on startup; safe to call repeatedly.

### Confidence Scoring

- **Accepted** ≥ 0.80 (`ACCEPT_THRESHOLD`)
- **Review** ≥ 0.50 (`REVIEW_THRESHOLD`)
- **Rejected** < 0.50

Score formula: `0.4 × ocr_confidence + 0.6 × llm_confidence`, penalized if Google Translate validation fails (unless the field is a proper noun).

### Database Schema

MySQL, no ORM (raw PyMySQL). Four tables:
- `property_records` — one row per document (PK: `document_id`)
- `property_dynamic_fields` — `{record_id, field_name, value, confidence, status}`
- `raw_extractions` — full JSON blob for audit
- `stamps` — detected stamp bounding boxes

### Spatial Graph

Plain Python dict adjacency (no networkx). Relation types: `right_of`, `below`, `aligned_h`, `aligned_v`, `near`. Max distance: `NEIGHBOR_MAX_DIST = 400px`.

## Configuration Constants (`src/config.py`)

All tuning knobs are here. Key ones:

| Constant | Default | Purpose |
|----------|---------|---------|
| `ACCEPT_THRESHOLD` | 0.80 | Accepted confidence cutoff |
| `REVIEW_THRESHOLD` | 0.50 | Review vs rejected cutoff |
| `MAX_RETRIES` | 2 | Retry loop limit |
| `NEIGHBOR_MAX_DIST` | 400 | Pixel distance for graph edges |
| `BLOB_GAP_RATIO` | 1.4 | Word→blob grouping threshold |
| `LINE_Y_TOLERANCE_RATIO` | 0.6 | Zone line y-alignment tolerance |

## Bilingual Support

Kannada characters are detected via Unicode range U+0C80–U+0CFF (`has_kannada()` in `src/utils/geometry.py`). Translation validation via Google Translate excepts proper nouns (names, places) to avoid false confidence penalties.

## Known Pitfalls (from AGENTS.md)

- **Zone fragility**: HoughLinesP is sensitive to image quality; always check `zones.json` when debugging wrong header detection.
- **Ambiguous headers**: Some Kannada labels map to multiple canonical fields — SchemaRegistry confidence threshold (0.7) prevents low-confidence cached mappings from being reused.
- **Kannada encoding**: Always handle Unicode Kannada strings carefully; do not use `len()` for display width.
- **Translation validation for proper nouns**: The `validation_node` intentionally skips penalization for name/place fields — this is by design, not a bug.
