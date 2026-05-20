from google.cloud import translate_v2 as translate

_client: translate.Client | None = None


def get_client() -> translate.Client | None:
    global _client
    if _client is None:
        try:
            _client = translate.Client()
        except Exception:
            return None
    return _client


def translate_kn_to_en(text: str) -> tuple[str, float]:
    """Returns (translated_text, confidence). Falls back to original on failure."""
    if not text or not text.strip():
        return text, 0.0
    client = get_client()
    if client is None:
        return text, 0.0
    try:
        detection = client.detect_language(text)
        lang = detection.get("language", "")
        det_conf = float(detection.get("confidence", 0.0))
        if lang != "kn" and det_conf > 0.8:
            return text, det_conf
        result = client.translate(text, source_language="kn", target_language="en")
        translated = result.get("translatedText", text)
        return translated, det_conf
    except Exception:
        return text, 0.0
