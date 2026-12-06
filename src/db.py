"""Unified storage for items from any platform."""
import sqlite3
from pathlib import Path

DB_PATH = Path("data/save2do.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id            TEXT PRIMARY KEY,   -- platform:native_id
    platform      TEXT NOT NULL,      -- youtube / reddit / x
    url           TEXT,
    title         TEXT,
    description   TEXT,
    tags          TEXT,               -- comma separated
    transcript    TEXT,
    author        TEXT,
    published_at  TEXT,
    duration_sec  INTEGER,
    is_short      INTEGER,
    query         TEXT,               -- search query used to collect
    label_category TEXT,              -- manual label: travel / food / beauty
    label_subgroup TEXT,              -- manual label inside the category
    collected_at  TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

FIELDS = ["id", "platform", "url", "title", "description", "tags", "transcript",
          "author", "published_at", "duration_sec", "is_short", "query",
          "label_category", "label_subgroup"]


def connect():
    DB_PATH.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute(SCHEMA)
    return con


def save_item(con, item: dict):
    row = {f: item.get(f) for f in FIELDS}
    cols = ", ".join(FIELDS)
    marks = ", ".join("?" for _ in FIELDS)
    con.execute(f"INSERT OR REPLACE INTO items ({cols}) VALUES ({marks})",
                [row[f] for f in FIELDS])
    con.commit()
