import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
SCHEMA_REGISTRY_PATH = DATA_DIR / "schema_registry.json"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "khata_extraction")

HEADER_MODEL = os.getenv("HEADER_MODEL", "gpt-4o-mini")
MAPPING_MODEL = os.getenv("MAPPING_MODEL", "gpt-4o-mini")

ACCEPT_THRESHOLD = 0.80
REVIEW_THRESHOLD = 0.50
MAX_RETRIES = 2

MIN_CELLS = 6  # minimum contours to trust cell-based detection; below this uses blob-row fallback

LINE_Y_TOLERANCE_RATIO = 0.6
BLOB_GAP_RATIO = 1.4
NEIGHBOR_MAX_DIST = 400
ZONE_LINE_MIN_LEN_RATIO = 0.4

KNOWN_FIELDS = {
    "owner_name": "VARCHAR(255)",
    "father_name": "VARCHAR(255)",
    "property_use": "VARCHAR(100)",
    "site_number": "VARCHAR(50)",
    "plot_number": "VARCHAR(50)",
    "survey_number": "VARCHAR(50)",
    "area": "VARCHAR(50)",
    "dimensions": "VARCHAR(100)",
    "registration_date": "VARCHAR(50)",
    "north": "VARCHAR(255)",
    "south": "VARCHAR(255)",
    "east": "VARCHAR(255)",
    "west": "VARCHAR(255)",
    "khata_number": "VARCHAR(50)",
    "ward_number": "VARCHAR(50)",
    "village": "VARCHAR(100)",
    "hobli": "VARCHAR(100)",
    "district": "VARCHAR(100)",
    "taluk": "VARCHAR(100)",
    "address": "TEXT",
    "latitude": "VARCHAR(50)",
    "longitude": "VARCHAR(50)",
    "property_type": "VARCHAR(100)",
    "epid_number": "VARCHAR(100)",
    "door_number": "VARCHAR(100)",
    "floor_number": "VARCHAR(50)",
    "built_up_area": "VARCHAR(50)",
    "assessment_number": "VARCHAR(100)",
    "street_name": "VARCHAR(255)",
    "locality": "VARCHAR(255)",
    "pin_code": "VARCHAR(20)",
    "construction_year": "VARCHAR(20)",
    "apartment_details": "TEXT",
}
