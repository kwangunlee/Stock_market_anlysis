"""
Ticker master repository.

Stores the universe of tradeable tickers (code, name, market, sector).
This table is the basis for the future search module — keeping it as a
separate concern means search can be added without touching data fetching.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from data_sources.base import TickerInfo

from .db import DEFAULT_DB_PATH, connect


class TickerRepository:
    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = db_path

    def upsert_many(self, tickers: list[TickerInfo]) -> int:
        if not tickers:
            return 0
        rows = [(t.code, t.name, t.market, t.sector) for t in tickers]
        with connect(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO tickers (code, name, market, sector)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    name = excluded.name,
                    market = excluded.market,
                    sector = excluded.sector,
                    updated_at = datetime('now')
                """,
                rows,
            )
        return len(rows)

    def get(self, code: str) -> Optional[TickerInfo]:
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT code, name, market, sector FROM tickers WHERE code = ?",
                (code,),
            ).fetchone()
        if row is None:
            return None
        return TickerInfo(
            code=row["code"], name=row["name"],
            market=row["market"], sector=row["sector"],
        )

    def list_all(self, market: Optional[str] = None) -> list[TickerInfo]:
        sql = "SELECT code, name, market, sector FROM tickers"
        params: list = []
        if market:
            sql += " WHERE market = ?"
            params.append(market.upper())
        sql += " ORDER BY code"

        with connect(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            TickerInfo(code=r["code"], name=r["name"],
                       market=r["market"], sector=r["sector"])
            for r in rows
        ]

    def count(self) -> int:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM tickers").fetchone()
        return int(row["n"])
