from src import config
from src.llm import client as llm
from src.llm.prompts import GLOBAL_RULES, TRANSLATION_VALIDATION_PROMPT
from src.models import FieldExtraction, LLMTranslationValidation
from src.ocr.translate import translate_kn_to_en
from src.state import PipelineState
from src.utils.geometry import has_kannada
from src.utils.logger import log

# Fields where translation-based validation is unreliable:
# bilingual proper nouns (e.g., "Y.R. ಜನಾರ್ದನರಾವ್") are routinely marked
# invalid by Google Translate even when they are correct values.
_SKIP_TRANSLATION_VALIDATION = {"owner_name", "father_name"}


def validate_translations(extractions: dict[str, FieldExtraction]) -> dict[str, FieldExtraction]:
    for field, ext in extractions.items():
        if not ext.value:
            continue
        if not has_kannada(ext.value) or field in _SKIP_TRANSLATION_VALIDATION:
            ext.translation_valid = True
            ext.translated = ext.value
            continue

        translated, _conf = translate_kn_to_en(ext.value)
        ext.translated = translated

        if not translated:
            ext.translation_valid = False
            continue
        if translated == ext.value:
            # Translator returned the original unchanged — likely a proper noun
            # or API failure. Do NOT penalise; treat as valid.
            ext.translation_valid = True
            continue

        try:
            resp = llm.parse(
                model=config.MAPPING_MODEL,
                system=GLOBAL_RULES,
                user=TRANSLATION_VALIDATION_PROMPT.format(
                    field=field, value=ext.value, translated=translated
                ),
                schema=LLMTranslationValidation,
            )
            ext.translation_valid = bool(resp.is_valid)
        except Exception as e:
            log.warning(f"[validation] LLM validation failed for {field}: {e}")
            ext.translation_valid = True  # don't penalize on infra failure
    return extractions


def validation_node(state: PipelineState) -> PipelineState:
    extractions = {k: FieldExtraction(**v) for k, v in (state.get("field_extractions") or {}).items()}
    extractions = validate_translations(extractions)
    log.info(
        "[validation] "
        + ", ".join(f"{f}={'ok' if e.translation_valid else 'bad'}" for f, e in extractions.items())
    )
    return {"field_extractions": {k: v.model_dump() for k, v in extractions.items()}}
