GLOBAL_RULES = """You are processing OCR output from a noisy, handwritten Kannada + English property document (Khata).

STRICT RULES:
- Do NOT hallucinate missing data.
- If uncertain, return multiple candidates or null.
- Prefer handwritten content over printed when conflicting.
- Preserve original text when possible.
- Output MUST be valid JSON matching the requested schema.
- All confidence values are between 0.0 and 1.0.
"""

HEADER_DETECTION_PROMPT = """Task: Identify which of the following text blobs are field headers (labels), and map them to canonical field names.

Use domain knowledge of Indian property/tax documents (Khata records, BBMP, BDA). Common fields include:
- owner_name (ಮಾಲೀಕರ ಹೆಸರು, Owner Name)
- father_name (ತಂದೆಯ ಹೆಸರು)
- property_use (ಬಳಕೆ, ಉಪಯೋಗ — own/rent/commercial)
- site_number, plot_number (Plot No, Site No, ನಿವೇಶನ ಸಂಖ್ಯೆ)
- area, dimensions (ವಿಸ್ತೀರ್ಣ, ಅಳತೆ)
- north / south / east / west (ಉತ್ತರ / ದಕ್ಷಿಣ / ಪೂರ್ವ / ಪಶ್ಚಿಮ — adjacent boundaries)
- khata_number, ward_number, village, district, taluk
- registration_date, address

Instructions:
1. Identify blobs that are headers/labels (not values).
2. Map each header to a canonical field name in snake_case English.
3. If a blob is clearly a value (a name, number, date), do NOT include it.
4. If a blob looks like a header but you cannot map it, use field_name "unknown".

Input blobs:
{blobs_json}

Return one entry per identified header with id, original_text, field_name (snake_case), and confidence."""

CANDIDATE_FILTER_PROMPT = """Task: Given a field header and nearby text candidates, decide which candidates are PLAUSIBLE values for the field.

Field: {field}
Header text: {header_text}

Candidates:
{candidates_json}

Instructions:
1. Evaluate each candidate independently.
2. Keep ones that could plausibly be a value for this field.
3. Reject obvious non-values (other headers, junk OCR, unrelated text).
4. Do NOT pick the final answer — just filter."""

VALUE_SELECTION_PROMPT = """Task: Select the most correct value for a given field from OCR candidates.

Field: {field}
Header text: {header_text}

Candidates (ranked by spatial proximity). Some candidates have relation="cell_below(merged)" —
these represent the ENTIRE CELL directly below the header, with all blobs in that cell
concatenated. Use them when the value spans multiple lines (e.g., a multi-line name or address).

{candidates_json}

Instructions:
1. Pick the best candidate based on:
   - semantic correctness for the field
   - typical values in property/Khata documents
   - OCR confidence
2. Khata cells often contain BOTH old and new plot/khata numbers (e.g., "1560/1625" and "1367"
   in the same cell). Pick the SINGLE MOST CURRENT/PRIMARY value, not the concatenation.
   Prefer the larger/longer-format number (e.g., "1560/1625" over "1367").
3. For multi-line values (full name + S/o + address), DO use the merged cell candidate.
4. Correct obvious OCR errors when confident (e.g., "0" → "O" in a name).
5. Handwritten text has noisy OCR. If a candidate plausibly resembles a real value
   (looks like a name, number, or date — even if mangled), pick it with LOWER confidence
   rather than returning null.
6. CRITICAL: Reject candidates that are themselves field LABELS (printed text describing a field,
   e.g., "ಮಾಲೀಕರ ಹೆಸರು" / "Owner Name", "ಬಳಕೆ" / "Use", "ಕಟ್ಟಡದ ನಂಬರು" / "Building Number" —
   these are HEADERS, never values).
7. Reject single punctuation marks, single digits that don't match field pattern, or page numbers.
8. If EVERY candidate is junk or a label, return value=null.
9. Provide alternatives if uncertain.
10. Give a brief reason for your choice."""

OCR_CORRECTION_PROMPT = """Task: Correct OCR output for a handwritten Kannada/English word in a property document.

Field context: {field}
Language hint: Kannada + English mix
Raw OCR candidates: {candidates_json}

Instructions:
1. These OCR outputs may be garbled. Infer the most likely intended word.
2. Use property-document context (e.g., property_use is often "ಸ್ವಂತ" / "ಬಾಡಿಗೆ" / "own" / "rent").
3. If the value is a name, preserve it exactly — do NOT translate names.
4. If uncertain, provide alternatives."""

TRANSLATION_VALIDATION_PROMPT = """Task: Validate if the extracted Kannada value's English translation is semantically meaningful for the field.

Field: {field}
Original Kannada value: {value}
English translation: {translated}

Instructions:
1. Does the translation make sense as a value for this field?
2. Mark is_valid true/false with confidence and a short reason."""

RETRY_DECISION_PROMPT = """Task: Decide whether the extracted value is reliable, or whether to retry with expanded context.

Field: {field}
Current value: {value}
Final confidence: {confidence}
Current context level: {context_level} (1 = direct neighbors, 2 = same row, 3 = same block)
Max retries remaining: {retries_left}

Instructions:
1. If confidence < 0.5 and retries_left > 0, recommend retry with next_context_level = current+1.
2. If confidence >= 0.5 OR no retries left, accept.
3. Give a short reason."""

# ---------- Simplified extractor prompts ----------

CANONICAL_MAPPING_SYSTEM = """You are extracting structured data from Indian property documents (Khata records).
These documents are from Karnataka and contain Kannada and/or English text.
Extract only fields you are confident about. Do not hallucinate values."""

CANONICAL_MAPPING_PROMPT = """Below are header-value pairs extracted via OCR from a Karnataka property document (Khata).
Headers may be in Kannada (ಕನ್ನಡ), English, or mixed. The document may be any of: BBMP Form 3,
BBMP ನಮೂನೆ 9, BDA khata, Gram Panchayat Form 9/11, e-Khata, or municipal khata (Mysuru, Mangaluru, etc.).
Wordings vary across formats — match by meaning, not just exact text.

Map each header to exactly one canonical field from this list:
{field_list}

=== KANNADA → CANONICAL FIELD MAPPINGS ===

Owner / person:
- ಮಾಲೀಕರ ಹೆಸರು / ಸ್ವತ್ತಿನ ಮಾಲೀಕನ ಹೆಸರು / ಮಾಲೀಕನ ಹೆಸರು / Owner Name → owner_name
- ತಂದೆ/ಗಂಡನ ಹೆಸರು / ತಂದೆ ಹೆಸರು / ಗಂಡನ ಹೆಸರು / Father Name / Husband Name → father_name

Property identifiers:
- ಖಾತಾ ಸಂಖ್ಯೆ / ಖಾತಾ ನಂ. / Khata No / Khata Number → khata_number
- ವಾರ್ಡ್ ಸಂಖ್ಯೆ / ವಾರ್ಡ್ ನಂ. / Ward No / Ward Number → ward_number
- ನಿವೇಶನ ಸಂಖ್ಯೆ / ನಿವೇಶನ ನಂ. / ಸೈಟ್ ನಂ. / Site No / Plot No → plot_number
- ಸರ್ವೆ ಸಂಖ್ಯೆ / ಸರ್ವೆ ನಂ. / Survey No / S.No → survey_number
- ಸ್ವತ್ತಿನ ಹೊಸ ಇ.ಪಿ.ಐ.ಡಿ ಸಂಖ್ಯೆ / ಇ.ಪಿ.ಐ.ಡಿ / EPID No / PID No / ಸ್ವತ್ತಿನ ID / Property ID → epid_number
- ತೆರಿಗೆ ಸಂಖ್ಯೆ / ಮೌಲ್ಯಮಾಪನ ಸಂಖ್ಯೆ / Assessment No / Tax No → assessment_number
- ಮನೆ ಸಂಖ್ಯೆ / ಬಾಗಿಲ ಸಂಖ್ಯೆ / Door No / House No / Building No → door_number
- ಅಂತಸ್ತು / ಮಹಡಿ / Floor No / Floor → floor_number
- ನಿರ್ಮಾಣ ವರ್ಷ / Year of Construction / Built Year → construction_year

Property type vs use (IMPORTANT — these are distinct):
- ಸ್ವತ್ತಿನ ತರಹ / ಸ್ವತ್ತಿನ ಪ್ರಕಾರ / Property Type / Type of Property → property_type
    (typical values: ಖಾಸಗಿ=Private, ವಾಸ=Residential, ವಾಣಿಜ್ಯ=Commercial, ಮಿಶ್ರ=Mixed)
- ಬಳಕೆ / ಉಪಯೋಗ / ಸ್ವತ್ತಿನ ಬಳಕೆ / Property Use / Usage → property_use
    (typical values: ಸ್ವಂತ=Own, ಬಾಡಿಗೆ=Rent, ಖಾಲಿ=Vacant)
- If a header is ambiguous, pick by the VALUE shape: "Private/Residential/Commercial" → property_type;
  "Own/Rent/Vacant" → property_use.

Area & dimensions:
- ನಿವೇಶನದ ವಿಸ್ತೀರ್ಣ / ನಿವೇಶನದ ವಿಸ್ತೀರ್ಣ (ಚ.ಮೀ.)/(ಚ.ಅ) / ನಿವೇಶನ ವಿಸ್ತೀರ್ಣ
  / ಒಟ್ಟು ವಿಸ್ತೀರ್ಣ / ವಿಸ್ತೀರ್ಣ / Area of the Site / Total Area / Plot Area → area
- ನಿವೇಶನದ ಅಳತೆ(ಅಡಿ./ಮೀ.) / ನಿವೇಶನದ ಅಳತೆ / ನಿವೇಶನ ಅಳತೆ / ಅಳತೆ / Site Dimensions → dimensions, its value is in the form: East-West X North-South
- ನಿರ್ಮಿತ ವಿಸ್ತೀರ್ಣ / ಕಟ್ಟಡದ ವಿಸ್ತೀರ್ಣ / Built-up Area / Carpet Area → built_up_area

Boundaries (ಚಕ್ಕುಬಂದಿ = cadastral boundary; the prefix may or may not be present):
- ಚಕ್ಕುಬಂದಿ - ಉತ್ತರ / ಉತ್ತರ / North → north
- ಚಕ್ಕುಬಂದಿ - ದಕ್ಷಿಣ / ದಕ್ಷಿಣ / South → south
- ಚಕ್ಕುಬಂದಿ - ಪೂರ್ವ / ಪೂರ್ವ / East → east
- ಚಕ್ಕುಬಂದಿ - ಪಶ್ಚಿಮ / ಪಶ್ಚಿಮ / West → west

Address parts:
- ಗ್ರಾಮ / Village → village
- ಹೋಬಳಿ / Hobli → hobli
- ತಾಲ್ಲೂಕು / ತಾಲೂಕು / Taluk / Taluka → taluk
- ಜಿಲ್ಲೆ / District → district
- ರಸ್ತೆ / ಕ್ರಾಸ್ / ಮುಖ್ಯ ರಸ್ತೆ / Road / Cross / Main Road → street_name
- ಬಡಾವಣೆ / ಲೇಔಟ್ / ಬಡಾವಣೆಯ ಹೆಸರು / Layout / Locality / Area Name → locality
- ಪಿನ್ ಕೋಡ್ / Pin Code / PIN → pin_code
- ವಿಳಾಸ / ಪೂರ್ಣ ವಿಳಾಸ / Address / Full Address → address

Geo & metadata:
- ಅಕ್ಷಾಂಶ / Latitude → latitude
- ರೇಖಾಂಶ / Longitude → longitude
- ನೋಂದಣಿ ದಿನಾಂಕ / Registration Date → registration_date

Apartment / multi-owner buildings (only present in apartment khatas):
- ಸ್ವತ್ತಿನ ವಿವರಗಳು (ಅಪಾರ್ಟ್ಮೆಂಟ್/ಬಹು ಮಾಲೀಕತ್ವದ ಕಟ್ಟಡಗಳಿಗೆ ಮಾತ್ರ)
  / Details of the Structure (only for apartment / multi-ownership buildings) → apartment_details

=== RULES ===
- Only include a match when you are confident (confidence ≥ 0.7).
- For Kannada headers, translate mentally then match to the canonical field.
- DIMENSIONS extraction: The value cell may contain Kannada direction labels mixed with the measurement,
  e.g. "ಪೂರ್ವ-ಪಶ್ಚಿಮ X ಉತ್ತರ-ದಕ್ಷಿಣ 12 X 18". Extract ONLY the numeric part: "12 X 18".
- AREA values: Accept formats like "222.97 / 2400" (sq.m / sq.ft), "216 sq ft", "20 guntas", or a plain number.
- BOUNDARIES values describe what borders that side (e.g. "ರಸ್ತೆ"=Road, "ನಿವೇಶನ ಸಂ. 48"=Plot No. 48).
- SEMANTIC FALLBACK: If a header doesn't match any synonym above but its meaning clearly maps to a
  canonical field (e.g. "ಸ್ವತ್ತಿನ ಬಳಕೆ ವಿಧಾನ" → property_use, "ಸ್ಥಳ" → locality), still emit the match.
  When uncertain between two candidates, lower confidence to ~0.7 and pick whichever's value shape best fits.
- DEDUPE: If the same canonical field appears more than once, keep the most confident match only.
- NEGATIVE: Section titles ("ಮಾಲೀಕರ ಮಾಹಿತಿ", "Property Information"), page numbers, document headers
  ("BBMP", "ನಮೂನೆ 9"), and form titles are NOT field labels — skip them.

Header-value pairs:
{pairs}

Return a JSON list of matches with canonical_field, value, and confidence (0.0–1.0)."""
