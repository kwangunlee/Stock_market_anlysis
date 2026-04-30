"""
FinanceDataReader-based data source.

FDR aggregates multiple backends (KRX, Yahoo, Naver, etc.). It's a useful
fallback when pykrx is unavailable.

Column convention from FDR.DataReader for KR stocks:
  Open, High, Low, Close, Volume, Change
"""
from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd

from .base import DataSource, TickerInfo


_OHLCV_RENAME = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Volume": "volume",
}


class FdrDataSource(DataSource):
    """Fallback data source — uses FinanceDataReader."""

    @property
    def name(self) -> str:
        return "fdr"

    def list_tickers(self, market: Optional[str] = None) -> list[TickerInfo]:
        import FinanceDataReader as fdr

        # FDR's KRX listing returns: Code, Name, Market, Sector, Industry, ...
        listing = fdr.StockListing("KRX")
        if listing is None or listing.empty:
            return []

        if market:
            listing = listing[listing["Market"].str.upper() == market.upper()]

        results: list[TickerInfo] = []
        for _, row in listing.iterrows():
            code = str(row.get("Code", "")).zfill(6)
            if not code or code == "000000":
                continue
            results.append(
                TickerInfo(
                    code=code,
                    name=str(row.get("Name", code)),
                    market=str(row.get("Market", "")).upper(),
                    sector=row.get("Sector") if "Sector" in row else None,
                )
            )
        return results

    def get_ohlcv(self, code: str, start: date, end: date) -> pd.DataFrame:
        import FinanceDataReader as fdr

        raw = fdr.DataReader(code, start, end)
        if raw is None or raw.empty:
            return self._normalize_ohlcv(pd.DataFrame())

        df = raw.rename(columns=_OHLCV_RENAME)
        df = df[[c for c in self.OHLCV_COLUMNS if c in df.columns]]
        return self._normalize_ohlcv(df)
