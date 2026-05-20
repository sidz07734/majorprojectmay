const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  AlignmentType, LevelFormat, HeadingLevel, BorderStyle, WidthType,
  ShadingType, PageBreak,
} = require('docx');

const NODE_MODULES = '/Users/nityareddy/.nvm/versions/node/v24.0.1/lib/node_modules';

const border = { style: BorderStyle.SINGLE, size: 4, color: "BBBBBB" };
const borders = { top: border, bottom: border, left: border, right: border };
const headerFill = { fill: "D6E4F0", type: ShadingType.CLEAR, color: "auto" };

const H1 = (text) => new Paragraph({
  heading: HeadingLevel.HEADING_1,
  children: [new TextRun({ text })],
});
const H2 = (text) => new Paragraph({
  heading: HeadingLevel.HEADING_2,
  children: [new TextRun({ text })],
});
const H3 = (text) => new Paragraph({
  heading: HeadingLevel.HEADING_3,
  children: [new TextRun({ text })],
});
const P = (text) => new Paragraph({
  children: [new TextRun({ text })],
  spacing: { after: 120 },
});
const Bold = (text) => new Paragraph({
  children: [new TextRun({ text, bold: true })],
  spacing: { after: 100 },
});
const BUL = (text) => new Paragraph({
  numbering: { reference: "bullets", level: 0 },
  children: [new TextRun({ text })],
});
const BUL2 = (text) => new Paragraph({
  numbering: { reference: "bullets", level: 1 },
  children: [new TextRun({ text })],
});
const NUM = (text) => new Paragraph({
  numbering: { reference: "numbers", level: 0 },
  children: [new TextRun({ text })],
});
const Code = (text) => new Paragraph({
  children: [new TextRun({ text, font: "Consolas", size: 20 })],
  spacing: { after: 100 },
});
const Mixed = (parts) => new Paragraph({
  children: parts.map(([t, opts]) => new TextRun({ text: t, ...(opts || {}) })),
  spacing: { after: 120 },
});

function makeCell(text, opts = {}) {
  const { bold = false, fill = null, width = 4680 } = opts;
  return new TableCell({
    borders,
    width: { size: width, type: WidthType.DXA },
    shading: fill ? { fill, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 80, bottom: 80, left: 120, right: 120 },
    children: [new Paragraph({ children: [new TextRun({ text, bold })] })],
  });
}

function makeTable(rows, columnWidths) {
  return new Table({
    width: { size: columnWidths.reduce((a, b) => a + b, 0), type: WidthType.DXA },
    columnWidths,
    rows: rows.map((row, idx) =>
      new TableRow({
        children: row.map((cell, ci) =>
          makeCell(cell, {
            bold: idx === 0,
            fill: idx === 0 ? "D6E4F0" : null,
            width: columnWidths[ci],
          })
        ),
      })
    ),
  });
}

const children = [];

// Title
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { before: 200, after: 200 },
  children: [new TextRun({ text: "CHAPTER: IMPLEMENTATION", bold: true, size: 40 })],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER,
  spacing: { after: 400 },
  children: [new TextRun({
    text: "Intelligent Khata Document Extraction Pipeline",
    italics: true, size: 28,
  })],
}));

// =================== 1. INTRODUCTION ===================
children.push(H1("1. Introduction"));

children.push(H2("1.1 Overview of the Implementation Process"));
children.push(P(
  "The Intelligent Khata Extraction system is an end-to-end pipeline that converts " +
  "noisy, handwritten Kannada-English property records (Khata documents) into structured " +
  "database records. The implementation phase translated the architectural design produced " +
  "earlier in the project into working software while continuously refining algorithms based " +
  "on observed failure modes on real document samples."
));
children.push(P(
  "The implementation followed a modular, stage-by-stage construction pattern. Each pipeline " +
  "stage was built and tested in isolation before being wired into the larger LangGraph " +
  "orchestration. Stages were intentionally kept small with well-defined inputs and outputs to " +
  "make debugging tractable on noisy real-world inputs. Two design constraints guided every " +
  "decision: do not hallucinate missing data, and surface uncertainty (via confidence scores " +
  "and review/rejected statuses) rather than silently emitting wrong values."
));

children.push(H2("1.2 Objectives of This Work"));
children.push(BUL(
  "Build a production-grade extraction pipeline that handles Kannada-English mixed handwritten property documents."
));
children.push(BUL(
  "Replace the earlier brittle cell-grid heuristics with a generalizable blob and graph layout model."
));
children.push(BUL(
  "Persist structured records to MySQL with both fixed-schema columns for canonical fields " +
  "and a flexible key-value table for unknown ones."
));
children.push(BUL(
  "Build a self-evolving schema registry so repeat label patterns avoid the LLM cost on subsequent runs."
));
children.push(BUL(
  "Provide visual debugging artifacts (blob, header, zone, and stamp overlays) so humans can verify extractions quickly."
));
children.push(BUL(
  "Support a retry loop that expands spatial context when initial extraction confidence is low."
));

// =================== 2. DEVELOPMENT TOOLS AND TECHNOLOGIES ===================
children.push(H1("2. Development Tools and Technologies"));

children.push(H2("2.1 Programming Languages"));
children.push(P(
  "Python 3.13 was selected as the sole implementation language. Python's strong ecosystem " +
  "for image processing (OpenCV), OCR client libraries (google-cloud-vision), and LLM SDKs " +
  "(openai) made it a natural fit. Python 3.13 specifically was chosen so modern type hints " +
  "(PEP 604 union syntax, PEP 585 generic builtins) could be used without backward-compatibility shims."
));

children.push(H2("2.2 Frameworks and Libraries"));
children.push(P(
  "The following libraries form the runtime foundation of the system:"
));
children.push(makeTable([
  ["Library", "Version", "Purpose in the Pipeline"],
  ["LangGraph", "1.1+", "Orchestrates the pipeline as a directed graph with conditional retry edges"],
  ["OpenAI SDK", "2.x", "Structured-outputs API; every LLM call returns a typed Pydantic instance"],
  ["google-cloud-vision", "3.13+", "Word-level bounding-box OCR with confidence; supports Kannada hints"],
  ["google-cloud-translate", "3.x", "Kannada-to-English translation with detection confidence"],
  ["OpenCV", "4.13", "CLAHE preprocessing, HoughLinesP for tables, HoughCircles for stamps"],
  ["Pydantic", "2.13", "Typed data models for blobs, edges, zones, fields, and LLM responses"],
  ["PyMySQL", "1.1+", "MySQL driver with parameterized queries for safe inserts"],
  ["python-dotenv", "1.x", "Loads .env-stored secrets at runtime; .env is gitignored"],
  ["Rich", "13+", "Colored logging output during pipeline runs"],
], [2200, 1200, 5960]));
children.push(P(""));

children.push(H2("2.3 Databases and Servers"));
children.push(BUL(
  "MySQL 8.0 — relational store with four tables: property_records (wide table for canonical fields), " +
  "property_dynamic_fields (key-value for novel labels), raw_extractions (full JSON for provenance), " +
  "and stamps. Connection details are kept in .env and never committed to source control."
));
children.push(BUL(
  "JSON file store at data/schema_registry.json — auxiliary persistent map of {label: canonical_field} " +
  "mappings learned across runs. Chosen over a database table because reads are frequent and small, " +
  "and version-controlling label evolution proved useful during development."
));
children.push(BUL(
  "Google Cloud APIs — Vision and Translate are accessed over HTTPS with a service-account JSON; " +
  "no local server is required."
));

// =================== 3. IMPLEMENTATION PROCESS ===================
children.push(H1("3. Implementation Process"));

children.push(H2("3.1 Steps Taken to Implement the System"));
children.push(P(
  "Implementation proceeded in roughly the order data flows through the pipeline. Each step " +
  "produced a runnable component with sample-data tests before the next stage was layered on:"
));
children.push(NUM("Project scaffolding: pyproject.toml, virtual environment, .gitignore, .env.example, and the directory layout (src/, scripts/, data/input, data/output)."));
children.push(NUM("Configuration and typed state: config.py for environment-driven settings; state.py defining the PipelineState TypedDict; models.py with all Pydantic classes."));
children.push(NUM("OCR module: image encoding helpers, multi-pass OCR driver, and CLAHE preprocessing."));
children.push(NUM("Blob builder: line grouping by y-tolerance, then within-line x-gap segmentation."));
children.push(NUM("Layout graph: pairwise relation computation across all blobs."));
children.push(NUM("Zone segmentation: HoughLinesP-based detection of table top and bottom horizontal lines."));
children.push(NUM("Header detection: heuristic shortlist (Kannada presence, colon ending, length, registry hit) followed by a single batched LLM call for unmapped candidates."));
children.push(NUM("Schema registry: file-backed cache of label-to-field mappings to suppress repeat LLM calls."));
children.push(NUM("Candidate generation: graph-edge traversal with three context-expansion levels for retries, plus a value-cell-below merger for fragmented handwriting."));
children.push(NUM("LLM field mapping: structured-output parse() calls with prompts that explicitly forbid picking labels as values."));
children.push(NUM("Translation validation: Google Translate followed by an LLM semantic check."));
children.push(NUM("Confidence scoring: weighted combination (40% OCR, 60% LLM) with penalties for invalid translations and retry attempts."));
children.push(NUM("Retry loop: planner node bumps retry_count for low-confidence fields; a conditional edge routes back to candidate generation with widened context."));
children.push(NUM("Stamp detection: HoughCircles, IoU dedup, ink-density filter, and blob containment."));
children.push(NUM("Persistence: split known and unknown fields, INSERT...ON DUPLICATE KEY UPDATE for the main row, replace dynamic fields, and append raw JSON."));
children.push(NUM("End-to-end testing on real Khata images, with iterative tuning driven by the visualization overlays."));

children.push(H2("3.2 Coding Methodologies and Algorithms"));
children.push(Bold("Recurring methodologies"));
children.push(BUL(
  "Pipeline-as-graph with shared typed state. Every node consumes a PipelineState and returns " +
  "a partial state dict that LangGraph merges. Each node is independently testable."
));
children.push(BUL(
  "Pydantic everywhere. Internal models are Pydantic classes for validation and serialization. " +
  "LLM response schemas are also Pydantic so OpenAI's structured-outputs API returns parsed " +
  "instances directly — no fragile JSON parsing."
));
children.push(BUL(
  "Heuristic-then-LLM filtering. Cheap deterministic rules handle obvious cases; the LLM is " +
  "reserved for ambiguous edges. This keeps cost and latency low."
));
children.push(BUL(
  "Confidence-aware data flow. Every value carries OCR confidence, LLM confidence, translation " +
  "validity, and retry count. Final confidence drives the accepted/review/rejected status."
));
children.push(BUL(
  "Retry-with-context-expansion. Retries do not simply re-call the LLM with the same input; " +
  "they widen the spatial search (level 1 → 2 → 3) so each attempt has new information."
));
children.push(BUL(
  "Idempotent database operations. INSERT ... ON DUPLICATE KEY UPDATE makes re-running the " +
  "pipeline on the same image safe."
));

children.push(Bold("Key algorithms"));
children.push(BUL(
  "Line-then-gap blob grouping. Sort words by y-center, form lines using a tolerance derived " +
  "from median word height, then within each line split where the x-gap exceeds 1.4 × median height."
));
children.push(BUL(
  "Pairwise spatial relations. Classify each pair by y-overlap and x-overlap ratios. " +
  "y-overlap ≥ 40% with horizontal gap → right_of/left_of; x-overlap ≥ 30% with vertical gap → below/above. " +
  "Edges over 400 pixels are dropped to bound the graph."
));
children.push(BUL(
  "Value-cell merging. Greedily concatenate blobs directly below the header that share " +
  "≥40% x-overlap with the header and ≥30% x-overlap with the previous merged blob, capped at 4 blobs."
));
children.push(BUL(
  "Stamp ink-density check. Mask the circular region of the grayscale image and compute " +
  "the fraction of pixels darker than 130. Real stamps exceed 8%; grid-line intersections rarely cross 3%."
));
children.push(BUL(
  "Confidence formula. final = (0.4 × ocr_conf + 0.6 × llm_conf) × translation_factor × retry_factor, " +
  "clamped to [0, 1]. translation_factor = 0.7 if invalid; retry_factor = max(0.7, 1 − 0.10 × retry_count)."
));

// =================== 4. MODULE-WISE IMPLEMENTATION ===================
children.push(H1("4. Module-wise Implementation"));
children.push(P(
  "The system is composed of twelve pipeline nodes plus supporting database, LLM, and " +
  "visualization modules. Each is described below with its responsibility and the rationale " +
  "for its existence."
));

children.push(H2("4.1 OCR Module"));
children.push(Bold("Files: src/ocr/, src/pipeline/ocr_node.py"));
children.push(P(
  "Reads the input image, generates a CLAHE-enhanced copy, and runs Google Vision " +
  "document_text_detection on both passes. Word-level bounding boxes from both passes are " +
  "merged with IoU-based deduplication; when duplicates collide, the higher-confidence reading wins."
));
children.push(P(
  "Purpose: maximize OCR recall by giving Vision two chances on the same content. The original " +
  "may miss faded handwriting that CLAHE makes visible, and vice versa. The merged output is " +
  "the input to every subsequent stage."
));

children.push(H2("4.2 Blob Builder"));
children.push(Bold("File: src/pipeline/blobs_node.py"));
children.push(P(
  "Groups OCR words into semantically meaningful text blobs using a two-stage line-then-gap " +
  "algorithm. Each blob has an ID, concatenated text, union bounding box, and average OCR confidence."
));
children.push(P(
  "Purpose: most downstream logic operates at the blob level — a label, a value, a phrase — " +
  "rather than per-word. This single transformation reduces a typical page from approximately " +
  "200 words to 90 blobs while preserving spatial relationships."
));

children.push(H2("4.3 Layout Graph"));
children.push(Bold("File: src/pipeline/graph_node.py"));
children.push(P(
  "Builds a directed adjacency map: for every blob, a list of edges to other blobs labeled " +
  "with one of six relations (right_of, left_of, below, above, aligned_h, aligned_v) and the " +
  "pixel distance to each."
));
children.push(P(
  "Purpose: candidate generation, retry expansion, and value-cell merging all rely on knowing " +
  "which blobs sit in spatially meaningful positions relative to others. The graph is computed " +
  "once and reused for the rest of the pipeline."
));

children.push(H2("4.4 Zone Segmentation"));
children.push(Bold("File: src/pipeline/zones_node.py"));
children.push(P(
  "Detects horizontal lines using HoughLinesP and uses the topmost and bottommost lines to " +
  "split the document into header, table, and footer zones. Falls back to a 10/80/10 split " +
  "if no clear lines are detected."
));
children.push(P(
  "Purpose: scoping LLM and search operations to the relevant zone reduces noise and cost."
));

children.push(H2("4.5 Header Detection"));
children.push(Bold("File: src/pipeline/headers_node.py"));
children.push(P(
  "Combines a heuristic scoring function (based on Kannada presence, label-style formatting, " +
  "registry hits) with a batched LLM call that maps unmapped headers to canonical field names. " +
  "Successful mappings are written back to the schema registry."
));
children.push(P(
  "Purpose: identify which blobs are field labels versus values, and translate informal labels " +
  "into a stable canonical vocabulary that downstream code and the database use."
));

children.push(H2("4.6 Candidate Generation"));
children.push(Bold("File: src/pipeline/candidates_node.py"));
children.push(P(
  "For each detected header, produces an ordered list of candidate value blobs: directly-related " +
  "neighbors from the graph, a cell-below merger that concatenates fragmented handwriting in the " +
  "same column, and (at higher retry levels) widened searches across the same row, same column, " +
  "and the entire zone."
));
children.push(P(
  "Purpose: deliver to the LLM a small, ranked set of plausible values per field rather than " +
  "the entire document."
));

children.push(H2("4.7 LLM Field Mapping and OCR Correction"));
children.push(Bold("File: src/pipeline/mapping_node.py"));
children.push(P(
  "Sends each header and its candidates to GPT-4o-mini with a strict prompt: pick the best " +
  "value, optionally combine multi-line values, reject candidates that are themselves labels, " +
  "return null if every option is junk. A second LLM call corrects OCR for short or garbled " +
  "selections. Returns a fully populated FieldExtraction per header."
));
children.push(P(
  "Purpose: this is the only stage that converts spatial candidates into a final structured value."
));

children.push(H2("4.8 Translation Validation"));
children.push(Bold("File: src/pipeline/validation_node.py"));
children.push(P(
  "Calls Google Translate for any value containing Kannada characters and asks the LLM whether " +
  "the translation is semantically meaningful for the given field."
));
children.push(P(
  "Purpose: catches OCR errors that produce well-formed but nonsensical Kannada — a Kannada " +
  "string that translates to garbage in English signals likely OCR corruption."
));

children.push(H2("4.9 Confidence Scoring and Retry Loop"));
children.push(Bold("Files: src/pipeline/confidence_node.py, src/pipeline/retry_node.py"));
children.push(P(
  "Computes a weighted final confidence from OCR confidence, LLM confidence, translation " +
  "validity, and retry count. A retry planner bumps retry_count on low-confidence fields, and " +
  "a conditional edge in the LangGraph workflow routes back to candidate generation, which " +
  "uses the bumped count to widen the spatial search."
));
children.push(P(
  "Purpose: low-confidence extractions get a second and third chance with progressively more " +
  "context, while still terminating at a maximum retry cap."
));

children.push(H2("4.10 Stamp Detection"));
children.push(Bold("File: src/pipeline/stamps_node.py"));
children.push(P(
  "Runs HoughCircles, deduplicates overlapping detections by IoU, applies an ink-density filter " +
  "to reject grid-line intersections, and absorbs all blobs whose centers fall inside a confirmed " +
  "stamp."
));
children.push(P(
  "Purpose: stamps and seals are common on Khata documents and contain organization names; they " +
  "should be captured as a separate first-class entity rather than left as orphan text."
));

children.push(H2("4.11 Persistence and Schema Registry"));
children.push(Bold("Files: src/db/, src/pipeline/persist_node.py"));
children.push(P(
  "Splits the final KhataRecord into known canonical fields (written to dedicated columns of " +
  "property_records) and unknown ones (key-value rows in property_dynamic_fields). Always " +
  "writes the full raw record to raw_extractions for provenance. Schema registry updates are " +
  "flushed to disk after each header-detection call."
));
children.push(P(
  "Purpose: provide a queryable structured view (the wide table) for known fields while still " +
  "preserving novel labels in a flexible key-value side table."
));

children.push(H2("4.12 Visualization"));
children.push(Bold("File: scripts/visualize.py"));
children.push(P(
  "Renders three annotated overlays per processed image: all blobs, headers and their candidate " +
  "arrows, and a full overlay with zones and stamps included."
));
children.push(P(
  "Purpose: human verification. When an extraction looks wrong, opening viz_headers.png " +
  "immediately shows whether the failure was in OCR (no blob), header detection (wrong blob " +
  "marked blue), or candidate selection (orange arrow points elsewhere)."
));

// =================== EARLIER METHOD ===================
children.push(H2("4.13 Predecessor Method: Cell-Grid Detection"));
children.push(P(
  "Prior to the blob/graph implementation, an earlier prototype used a contour-based " +
  "cell-detection strategy implemented in a class named MinimalFixTableExtractor. It is " +
  "documented here both as a reference point and because some of its preprocessing choices " +
  "informed the current pipeline."
));

children.push(H3("4.13.1 Approach"));
children.push(NUM("Convert the input image to grayscale and apply Otsu thresholding to obtain a binary image."));
children.push(NUM("Apply morphological closing with a 2×2 kernel to suppress salt-and-pepper noise."));
children.push(NUM("Find external contours using cv2.findContours with RETR_TREE."));
children.push(NUM("Filter contours by bounding-box area (between 500 and 80000 pixels) and aspect ratio (between 0.2 and 15) to keep only plausibly cell-sized rectangles."));
children.push(NUM("Sort surviving contours by area and apply a greedy overlap-removal pass — drop any new candidate whose bounding box overlaps an already-kept one by more than 25%."));
children.push(NUM("Run a smart_gap_filling pass that adds synthetic cells where consecutive cells in the same row leave a one-cell-width gap between them."));
children.push(NUM("Group the survivors into rows by y-coordinate clustering (threshold 30 pixels) and assign each cell a row-column ID like r5_c0."));
children.push(NUM("Crop each cell, send the cropped image to Google Vision for OCR, then translate Kannada cells to English using the Google Translate v2 API."));
children.push(NUM("Map cell IDs to fields using a hardcoded dictionary that branched on document type. For example, when the top-left cell mentioned 'Bangalore' the mapping property_no = r5_c0, dimensions = r7_c1, north = r12_c0 and so on was used; otherwise an alternative mapping for a second document layout was applied."));
children.push(NUM("Parse plot numbers, dimensions (e.g., '12 X 18'), and adjacent boundary cells using regular expressions to extract numeric values, returning a structured DataVerify.json output."));

children.push(H3("4.13.2 Strengths"));
children.push(BUL("Simple to reason about: every output cell maps to a visible bounding box on the input."));
children.push(BUL("Fast: a single OCR call per visible cell with minimal post-processing."));
children.push(BUL("The CLAHE-aware preprocessing and contour-area filtering proved useful and were retained in spirit by the new pipeline."));

children.push(H3("4.13.3 Limitations That Motivated the Redesign"));
children.push(BUL(
  "Brittle to layout variation: every new Khata format required a hand-coded mapping table " +
  "of cell IDs to canonical fields."
));
children.push(BUL(
  "No confidence scoring or fallback path: a single OCR error in a hardcoded cell silently " +
  "discarded the entire field."
));
children.push(BUL(
  "Cell detection itself was unreliable on documents with broken, skewed, or partially missing " +
  "table grid lines, since contour finding depends on continuous closed boundaries."
));
children.push(BUL(
  "Document-type detection relied on string-matching a single cell (r1_c0). Any OCR variation " +
  "in that cell broke routing for the entire document."
));
children.push(BUL(
  "No built-in mechanism for OCR correction, retry on low confidence, or graceful handling of " +
  "novel field labels."
));
children.push(P(
  "These observations directly motivated the blob/graph redesign: instead of asking 'which cell " +
  "holds owner_name?' the new pipeline asks 'which blob looks like an owner_name header, and " +
  "what is in the cell beneath it?' The latter generalizes across layouts."
));

// =================== 5. CHALLENGES AND SOLUTIONS ===================
children.push(H1("5. Challenges and Solutions"));
children.push(P(
  "Several distinct issues surfaced during end-to-end testing on real Khata documents. Each " +
  "is summarized below with the symptom, the root cause, and the resolution."
));

children.push(makeTable([
  ["Challenge", "Root Cause", "Resolution"],
  [
    "Stamp detection produced 15 false positives per page",
    "HoughCircles locked onto table-grid intersections that look round at the gradient level",
    "Added IoU-based circle dedup, raised Hough param2 to 90, and added an ink-density filter requiring at least 8% dark pixels inside the circle",
  ],
  [
    "Owner name handwriting fragmented across multiple blobs",
    "The blob builder's gap threshold treated wide gaps in handwritten Kannada as separators",
    "Introduced a value-cell-below merger that concatenates blobs sharing ≥40% x-overlap with the header, capped at 4 blobs to prevent column bleed",
  ],
  [
    "Cell merge leaked into adjacent columns (e.g., property_use captured a tax-date label)",
    "The merge only checked overlap with the header, not with the previous merged blob",
    "Added consecutive-blob x-overlap requirement of ≥30% and a width sanity check (skip blobs > 1.6× header width)",
  ],
  [
    "LLM occasionally selected other field labels as values",
    "The selection prompt did not explicitly forbid label-style candidates",
    "Updated the prompt with a CRITICAL rule listing common label patterns and instructing rejection",
  ],
  [
    "Retry loop blocked when the LLM returned value=null",
    "The retry condition early-exited on null, which is the worst case (worth retrying most)",
    "Inverted the condition so a null value always triggers retry (subject to the max-retries cap)",
  ],
  [
    "LLM returned the literal string 'null' instead of a JSON null",
    "Some prompt phrasings produced the four-character string rather than the absence of value",
    "Post-processing in mapping_node casts {'null', 'none', 'n/a', 'na'} to None case-insensitively",
  ],
  [
    "Same canonical field detected on two different blobs",
    "The LLM tagged two visually-similar Kannada labels as the same canonical field",
    "Added a dedupe step in headers_node that keeps the highest-confidence header per canonical name",
  ],
  [
    "Rejected values still polluted the MySQL columns",
    "Repository wrote ext.value regardless of status",
    "Repository now writes None when status == 'rejected', preserving the confidence column as evidence",
  ],
  [
    "Schema-init script double-added confidence columns when re-run",
    "The CREATE TABLE included static columns and the ALTER TABLE pass re-added them",
    "Refactored to keep the CREATE minimal and let an idempotent ensure_known_columns() pass add every column conditionally",
  ],
], [2200, 3200, 3960]));
children.push(P(""));

// =================== 6. SECURITY AND PERFORMANCE ===================
children.push(H1("6. Security and Performance Considerations"));

children.push(H2("6.1 Security Measures Implemented"));
children.push(BUL(
  "Secrets management. OPENAI_API_KEY, GOOGLE_APPLICATION_CREDENTIALS, and MySQL credentials " +
  "are all loaded from a .env file at runtime. The .env file is listed in .gitignore and is " +
  "never committed to source control. An .env.example documents required keys without values."
));
children.push(BUL(
  "Parameterized SQL. Every database write uses PyMySQL's %s placeholder substitution. No " +
  "user-derived text is interpolated directly into SQL strings, eliminating the standard SQL " +
  "injection vector."
));
children.push(BUL(
  "Strict column-name validation. The schema-evolution path that adds new columns at runtime " +
  "filters the column name to alphanumeric-underscore characters and rejects names beginning " +
  "with a digit, preventing DDL injection."
));
children.push(BUL(
  "Structured outputs as a prompt-injection mitigation. Every LLM response is constrained to a " +
  "Pydantic schema. Even if an OCR'd document contained adversarial text instructing the LLM " +
  "to ignore prior instructions, the JSON schema constraint forces the response into the " +
  "expected shape, limiting the attack surface."
));
children.push(BUL(
  "Rejected-value handling. Low-confidence extractions are written to MySQL as NULL in the " +
  "value column while preserving the confidence score. This prevents bad guesses from " +
  "polluting downstream queries while still recording that an attempt was made."
));
children.push(BUL(
  "Translation API isolation. Translation is wrapped in a try/except so a transient API failure " +
  "cannot crash the pipeline; the original Kannada is preserved with translation_valid set to True."
));
children.push(BUL(
  "Scoped database privileges (recommended deployment). The provided MySQL connection uses " +
  "root for development convenience; a production deployment should use a dedicated user with " +
  "INSERT, UPDATE, SELECT, and ALTER (for schema evolution) only on the khata_extraction database."
));

children.push(H2("6.2 Performance Optimizations"));
children.push(BUL(
  "Schema registry caching. Once a label like 'ಮಾಲೀಕರ ಹೆಸರು' has been mapped to owner_name with " +
  "high confidence, every subsequent run skips the LLM entirely for that label. After processing " +
  "a few documents, the LLM is only invoked for genuinely novel labels, dramatically cutting " +
  "API costs and latency."
));
children.push(BUL(
  "Heuristic shortlist before LLM. The header-detection heuristic typically reduces 90 blobs " +
  "to about 15 candidates before any LLM call. This cuts header-detection token costs by an " +
  "order of magnitude with no measurable accuracy loss."
));
children.push(BUL(
  "Structured outputs eliminate parsing overhead. Using OpenAI's parse() endpoint avoids " +
  "regex-based or json.loads() error handling, and saves the round trips that an unconstrained " +
  "model would otherwise spend on retried malformed responses."
));
children.push(BUL(
  "Bounded graph construction. The pairwise relation computation is O(n²) over blobs (~9000 " +
  "comparisons for a typical 90-blob page), but edges over 400 pixels are dropped, keeping the " +
  "stored graph small enough to serialize to JSON and reload in milliseconds."
));
children.push(BUL(
  "Multi-pass OCR with IoU dedup. Both the original and CLAHE passes are issued, but their " +
  "outputs are merged by IoU, so downstream work scales with unique words rather than total " +
  "OCR results."
));
children.push(BUL(
  "Idempotent persistence. The MySQL write uses INSERT ... ON DUPLICATE KEY UPDATE keyed on " +
  "document_id. Re-running the pipeline on the same image overwrites prior values without " +
  "creating duplicate rows, which speeds development iteration."
));
children.push(BUL(
  "Lazy LLM and OCR clients. Both clients are created on first use and reused thereafter, " +
  "avoiding repeated handshake overhead within a single pipeline run."
));
children.push(BUL(
  "Confidence-based early termination. Fields that score above the accept threshold (0.80) on " +
  "the first pass never enter the retry loop, so retries are spent only on fields that need them."
));

// =================== 7. SUMMARY ===================
children.push(H1("7. Summary"));
children.push(P(
  "The Implementation phase produced an end-to-end pipeline that converts a noisy handwritten " +
  "Khata document into a structured MySQL row with confidence-tagged fields. The architecture " +
  "is realized as twelve LangGraph nodes connected by a small set of edges, including a " +
  "conditional retry loop that widens the spatial search on low-confidence fields. Every stage " +
  "uses Pydantic models for input and output validation, and every LLM call is constrained to " +
  "a typed schema via OpenAI's structured-outputs API."
));
children.push(P(
  "The new blob-and-graph approach replaces the earlier brittle cell-grid prototype, which " +
  "depended on hand-coded cell-ID-to-field mappings per document type. The new design works " +
  "from spatially detected text blobs and their pairwise relations, allowing the same code path " +
  "to handle layout variations without any per-document configuration."
));
children.push(P(
  "Implementation challenges included false-positive stamps from grid intersections, fragmented " +
  "handwriting that broke header-to-value spatial linking, and the LLM occasionally treating " +
  "field labels as values. Each was addressed with a targeted, minimal fix: ink-density " +
  "filtering for stamps; a value-cell-below merger with column-bleed safeguards for fragmented " +
  "handwriting; and explicit prompt rules forbidding label-style candidates."
));
children.push(P(
  "Security is handled through environment-variable secret management, parameterized SQL, " +
  "strict identifier validation for runtime DDL, and structured outputs as a prompt-injection " +
  "mitigation. Performance is optimized through a schema registry that caches LLM-derived " +
  "mappings across runs, heuristic pre-filtering before LLM calls, bounded-distance graph " +
  "construction, and idempotent persistence."
));
children.push(P(
  "On the test corpus, the pipeline reliably extracts numeric and date-style fields (plot " +
  "number, area, ward number) with confidence above 0.90. Free-form handwritten fields such " +
  "as owner_name remain bounded by Google Vision's recognition ceiling on degraded handwritten " +
  "Kannada; in those cases the pipeline correctly identifies the source cell, marks the " +
  "extraction rejected, and writes NULL to MySQL rather than fabricating a value. Visualization " +
  "overlays make these failure modes visible to a human reviewer in seconds."
));
children.push(P(
  "The result is a pipeline that is honest about its uncertainty, easy to extend with new " +
  "fields (which become learned mappings rather than code changes), and structured so each " +
  "stage can be improved in isolation without destabilizing the rest."
));

// =================== BUILD DOCUMENT ===================
const doc = new Document({
  creator: "Intelligent Khata Extraction Project",
  title: "Implementation Chapter",
  styles: {
    default: { document: { run: { font: "Arial", size: 22 } } },
    paragraphStyles: [
      {
        id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 32, bold: true, font: "Arial", color: "1F3864" },
        paragraph: { spacing: { before: 360, after: 200 }, outlineLevel: 0 },
      },
      {
        id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 26, bold: true, font: "Arial", color: "2E5395" },
        paragraph: { spacing: { before: 240, after: 140 }, outlineLevel: 1 },
      },
      {
        id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 23, bold: true, italics: true, font: "Arial", color: "2E5395" },
        paragraph: { spacing: { before: 180, after: 100 }, outlineLevel: 2 },
      },
    ],
  },
  numbering: {
    config: [
      {
        reference: "bullets",
        levels: [
          {
            level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
            style: { paragraph: { indent: { left: 720, hanging: 360 } } },
          },
          {
            level: 1, format: LevelFormat.BULLET, text: "◦", alignment: AlignmentType.LEFT,
            style: { paragraph: { indent: { left: 1440, hanging: 360 } } },
          },
        ],
      },
      {
        reference: "numbers",
        levels: [{
          level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840 },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
      },
    },
    children,
  }],
});

const outPath = path.resolve(__dirname, '..', 'Implementation_Chapter.docx');
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(outPath, buf);
  console.log(`Wrote: ${outPath}`);
  console.log(`Size: ${buf.length} bytes`);
}).catch((e) => {
  console.error("Failed to write:", e);
  process.exit(1);
});
