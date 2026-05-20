import json
from pathlib import Path
from threading import Lock

from src import config


class SchemaRegistry:
    """File-based memory of {original_label: canonical_field} mappings.

    Reduces LLM calls over time as the same labels recur across documents.
    """

    _lock = Lock()

    def __init__(self, path: Path | None = None):
        self.path = path or config.SCHEMA_REGISTRY_PATH
        self.data: dict[str, dict] = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    def lookup(self, label: str) -> str | None:
        key = label.strip().lower()
        entry = self.data.get(key)
        if entry and entry.get("confidence", 0) >= 0.7:
            return entry["canonical"]
        return None

    def add(self, label: str, canonical: str, confidence: float) -> None:
        key = label.strip().lower()
        existing = self.data.get(key)
        if existing and existing.get("confidence", 0) >= confidence:
            return
        self.data[key] = {
            "canonical": canonical,
            "confidence": float(confidence),
            "original": label,
        }

    def all_known_fields(self) -> set[str]:
        return {v["canonical"] for v in self.data.values()}
