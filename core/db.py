"""
SQLite database layer.

Tables:
  tickers      — ticker master (code, name, market, sector)
  prices       — daily OHLCV time series (code + date PK)
  favorites    — user's favorite tickers (small, can be committed to git)
  meta         — sync state per ticker (last_synced_date, source, etc.)

Design choices:
  - One DB file per app instance (default: data/stock.db)
  - WAL mode for safe concurrent reads while updating
  - Indices on (code) and (date) for fast slicing
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

DEFAULT_DB_PATH = Path("data/stock.db")


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tickers (
    code      TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    market    TEXT NOT NULL,
    sector    TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tickers_name   ON tickers(name);
CREATE INDEX IF NOT EXISTS idx_tickers_market ON tickers(market);

CREATE TABLE IF NOT EXISTS prices (
    code   TEXT NOT NULL,
    date   TEXT NOT NULL,        -- YYYY-MM-DD
    open   INTEGER NOT NULL,
    high   INTEGER NOT NULL,
    low    INTEGER NOT NULL,
    close  INTEGER NOT NULL,
    volume INTEGER NOT NULL,
    PRIMARY KEY (code, date)
);

CREATE INDEX IF NOT EXISTS idx_prices_code ON prices(code);
CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date);

CREATE TABLE IF NOT EXISTS favorites (
    code       TEXT PRIMARY KEY,
    note       TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS meta (
    code              TEXT PRIMARY KEY,
    last_synced_date  TEXT,        -- YYYY-MM-DD of last row in prices
    last_sync_run_at  TEXT,        -- timestamp of last sync attempt
    source            TEXT
);
"""


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create the DB file (if needed) and ensure schema exists."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)


@contextmanager
def connect(db_path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """
    Yield a configured sqlite3 connection.
    - WAL journal: allows concurrent reads while a writer is active
    - foreign_keys ON
    - row_factory = sqlite3.Row for dict-like access
    """
    conn = sqlite3.connect(str(db_path), detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
