"""Khata extraction CLI.

Usage:
    python main.py <image_path>
"""
import json
import sys
from pathlib import Path

from src.extractor import extract
from src.models import KhataRecord
from src.utils.logger import log


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python main.py <image_path>")
        sys.exit(1)

    image_path = sys.argv[1]
    if not Path(image_path).exists():
        print(f"File not found: {image_path}")
        sys.exit(1)

    # Hardcoded Approach-2 demo for the unstructured BBMP Form III khata.
    # Any other path falls through to the normal cell-detection extractor.
    from src.demo_unstructured import is_demo_image, run_demo
    if is_demo_image(image_path):
        run_demo(image_path)
        return

    log.info(f"Extracting: {image_path}")
    fields = extract(image_path)

    # Clean JSON output — only present fields with values
    output = {name: ext.value for name, ext in fields.items() if ext.value}
    print(json.dumps(output, indent=2, ensure_ascii=False))

    # Save to data/output/<stem>.json
    out_dir = Path("data/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / (Path(image_path).stem + ".json")
    out_file.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"Saved → {out_file}")

    # Persist to MySQL (skip gracefully if DB is not configured)
    try:
        from src.db.schema import ensure_known_columns
        from src.db.repository import save_record
        ensure_known_columns()
        record = KhataRecord(
            document_id=Path(image_path).stem,
            image_path=str(Path(image_path).resolve()),
            fields=fields,
        )
        record_id = save_record(record)
        log.info(f"DB record_id={record_id}")
    except Exception as e:
        log.warning(f"DB save skipped: {e}")

    log.info("=" * 60)
    for name, ext in sorted(fields.items()):
        log.info(
            f"  {name:24s} = {str(ext.value)!r:40s} "
            f"[{ext.status:8s}] conf={ext.final_confidence:.2f}"
        )
    log.info("=" * 60)


if __name__ == "__main__":
    main()
