"""Idempotent: creates database, tables, and known columns. Safe to re-run."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.db.schema import init_database

if __name__ == "__main__":
    init_database()
    print("✅ Database initialized")
