"""
Price repository — read/write OHLCV time series to SQLite.

Key responsibilities:
  - Bulk upsert (idempotent: re-running today's sync is safe)
  - Range queries returning canonical-schema DataFrames
  - "What's the latest stored date for X?" — needed by the updater for
    incremental syncs
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from .db import DEFAULT_DB_PATH, connect


class PriceRepository:
    """Persist and query OHLCV data."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = db_path

    # ---------- write ----------
    def upsert_ohlcv(self, code: str, df: pd.DataFrame) -> int:
        """
        Insert-or-replace OHLCV rows for `code`. Returns rows written.

        `df` must conform to DataSource canonical schema:
          DatetimeIndex 'date' + columns [open, high, low, close, volume]
        """
        if df is None or df.empty:
            return 0

        # Convert to list of tuples
        rows = []
        for ts, row in df.iterrows():
            d = pd.Timestamp(ts).date().isoformat()
            rows.append(
                (code, d, int(row["open"]), int(row["high"]),
                 int(row["low"]), int(row["close"]), int(row["volume"]))
            )

        with connect(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO prices (code, date, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(code, date) DO UPDATE SET
                    open=excluded.open,
                    high=excluded.high,
                    low=excluded.low,
                    close=excluded.close,
                    volume=excluded.volume
                """,
                rows,
            )

            # Update sync meta
            last_date = max(r[1] for r in rows)
            conn.execute(
                """
                INSERT INTO meta (code, last_synced_date, last_sync_run_at)
                VALUES (?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    last_synced_date = excluded.last_synced_date,
                    last_sync_run_at = excluded.last_sync_run_at
                """,
                (code, last_date, datetime.now().isoformat(timespec="seconds")),
            )

        return len(rows)

    # ---------- read ----------
    def get_ohlcv(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
    ) -> pd.DataFrame:
        """Return stored OHLCV in canonical schema."""
        sql = "SELECT date, open, high, low, close, volume FROM prices WHERE code = ?"
        params: list = [code]
        if start:
            sql += " AND date >= ?"
            params.append(start.isoformat())
        if end:
            sql += " AND date <= ?"
            params.append(end.isoformat())
        sql += " ORDER BY date ASC"

        with connect(self.db_path) as conn:
            df = pd.read_sql_query(sql, conn, params=params, parse_dates=["date"])

        if df.empty:
            df = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
            df.index = pd.DatetimeIndex([], name="date")
            return df

        df = df.set_index("date")
        df.index.name = "date"
        return df

    def latest_stored_date(self, code: str) -> Optional[date]:
        """The most recent date we have stored for `code`, or None."""
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT last_synced_date FROM meta WHERE code = ?", (code,)
            ).fetchone()

        if row is None or row["last_synced_date"] is None:
            return None
        return date.fromisoformat(row["last_synced_date"])

    def row_count(self, code: Optional[str] = None) -> int:
        """Count of stored price rows (total or for one ticker)."""
        with connect(self.db_path) as conn:
            if code:
                row = conn.execute(
                    "SELECT COUNT(*) AS n FROM prices WHERE code = ?", (code,)
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS n FROM prices").fetchone()
        return int(row["n"])
