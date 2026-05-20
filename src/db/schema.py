from src import config
from src.db.client import connect, connect_no_db
from src.utils.logger import log


CREATE_DATABASE = (
    f"CREATE DATABASE IF NOT EXISTS {config.MYSQL_DATABASE} "
    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
)

CREATE_PROPERTY_RECORDS = """
CREATE TABLE IF NOT EXISTS property_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    document_id VARCHAR(255) NOT NULL UNIQUE,
    image_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
"""

CREATE_DYNAMIC_FIELDS = """
CREATE TABLE IF NOT EXISTS property_dynamic_fields (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id INT NOT NULL,
    field_name VARCHAR(255) NOT NULL,
    value TEXT,
    raw_kannada TEXT,
    translated TEXT,
    confidence FLOAT,
    status VARCHAR(20),
    INDEX idx_record (record_id),
    INDEX idx_field (field_name),
    FOREIGN KEY (record_id) REFERENCES property_records(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
"""

CREATE_RAW_EXTRACTIONS = """
CREATE TABLE IF NOT EXISTS raw_extractions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    document_id VARCHAR(255) NOT NULL,
    raw_json JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_doc (document_id)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
"""

CREATE_STAMPS = """
CREATE TABLE IF NOT EXISTS stamps (
    id INT AUTO_INCREMENT PRIMARY KEY,
    record_id INT NOT NULL,
    bbox_json TEXT,
    text TEXT,
    INDEX idx_record (record_id),
    FOREIGN KEY (record_id) REFERENCES property_records(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
"""


def _column_exists(cur, table: str, column: str) -> bool:
    cur.execute(
        """
        SELECT COUNT(*) AS c FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
        """,
        (config.MYSQL_DATABASE, table, column),
    )
    return cur.fetchone()["c"] > 0


def ensure_known_columns() -> list[str]:
    """Idempotently add columns for every field in config.KNOWN_FIELDS plus *_confidence."""
    added: list[str] = []
    with connect() as conn:
        with conn.cursor() as cur:
            for field, sqltype in config.KNOWN_FIELDS.items():
                if not _column_exists(cur, "property_records", field):
                    cur.execute(f"ALTER TABLE property_records ADD COLUMN {field} {sqltype}")
                    added.append(field)
                conf_col = f"{field}_confidence"
                if not _column_exists(cur, "property_records", conf_col):
                    cur.execute(f"ALTER TABLE property_records ADD COLUMN {conf_col} FLOAT")
                    added.append(conf_col)
        conn.commit()
    return added


def ensure_dynamic_column(field: str, sqltype: str = "TEXT") -> None:
    """Used at insert-time when a brand-new canonical field appears."""
    safe = "".join(ch for ch in field if ch.isalnum() or ch == "_")
    if not safe or safe[0].isdigit():
        raise ValueError(f"unsafe column name: {field}")
    with connect() as conn:
        with conn.cursor() as cur:
            if not _column_exists(cur, "property_records", safe):
                cur.execute(f"ALTER TABLE property_records ADD COLUMN {safe} {sqltype}")
                cur.execute(f"ALTER TABLE property_records ADD COLUMN {safe}_confidence FLOAT")
        conn.commit()


def init_database() -> None:
    with connect_no_db() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_DATABASE)

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_PROPERTY_RECORDS)
            cur.execute(CREATE_DYNAMIC_FIELDS)
            cur.execute(CREATE_RAW_EXTRACTIONS)
            cur.execute(CREATE_STAMPS)
        conn.commit()

    added = ensure_known_columns()
    if added:
        log.info(f"[db] added columns: {added}")
    log.info(f"[db] schema ready in `{config.MYSQL_DATABASE}`")
