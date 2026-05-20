import json

from src import config
from src.db.client import connect
from src.db.schema import ensure_dynamic_column
from src.models import FieldExtraction, KhataRecord
from src.utils.logger import log


def _split_known_unknown(record: KhataRecord) -> tuple[dict[str, FieldExtraction], dict[str, FieldExtraction]]:
    known: dict[str, FieldExtraction] = {}
    unknown: dict[str, FieldExtraction] = {}
    for field, ext in record.fields.items():
        if field in config.KNOWN_FIELDS:
            known[field] = ext
        else:
            unknown[field] = ext
    return known, unknown


def save_record(record: KhataRecord) -> int:
    known, unknown = _split_known_unknown(record)

    columns = ["document_id", "image_path"]
    values: list = [record.document_id, record.image_path]
    placeholders = ["%s", "%s"]
    updates: list[str] = []

    for field, ext in known.items():
        # Don't pollute the column with rejected guesses; keep the confidence as evidence.
        column_value = ext.value if ext.status != "rejected" else None
        columns.append(field)
        values.append(column_value)
        placeholders.append("%s")
        updates.append(f"{field}=VALUES({field})")

        conf_col = f"{field}_confidence"
        columns.append(conf_col)
        values.append(ext.final_confidence)
        placeholders.append("%s")
        updates.append(f"{conf_col}=VALUES({conf_col})")

    updates.append("image_path=VALUES(image_path)")

    sql_main = (
        f"INSERT INTO property_records ({', '.join(columns)}) "
        f"VALUES ({', '.join(placeholders)}) "
        f"ON DUPLICATE KEY UPDATE {', '.join(updates)}"
    )

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql_main, values)
            cur.execute("SELECT id FROM property_records WHERE document_id = %s", (record.document_id,))
            row = cur.fetchone()
            record_id = row["id"]

            cur.execute("DELETE FROM property_dynamic_fields WHERE record_id = %s", (record_id,))
            for field, ext in unknown.items():
                cur.execute(
                    """
                    INSERT INTO property_dynamic_fields
                        (record_id, field_name, value, raw_kannada, translated, confidence, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        record_id,
                        field,
                        ext.value,
                        ext.raw_kannada,
                        ext.translated,
                        ext.final_confidence,
                        ext.status,
                    ),
                )

            cur.execute(
                "INSERT INTO raw_extractions (document_id, raw_json) VALUES (%s, %s)",
                (record.document_id, record.model_dump_json()),
            )

            cur.execute("DELETE FROM stamps WHERE record_id = %s", (record_id,))
            for stamp in record.stamps:
                cur.execute(
                    "INSERT INTO stamps (record_id, bbox_json, text) VALUES (%s, %s, %s)",
                    (record_id, json.dumps(stamp.bbox.model_dump()), stamp.text),
                )
        conn.commit()

    log.info(f"[db] saved record_id={record_id} known={len(known)} dynamic={len(unknown)}")
    return record_id
