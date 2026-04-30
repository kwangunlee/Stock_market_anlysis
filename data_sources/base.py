"""
Abstract base class for stock data sources.

Any new data source (KRX OpenAPI, pykrx, FinanceDataReader, mock, etc.)
must implement this interface. The rest of the application talks only
to this abstraction — swapping sources requires no changes elsewhere.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Optional

import pandas as pd


@dataclass(frozen=True)
class TickerInfo:
    """Static information about a single ticker (stock)."""
    code: str           # e.g. "005930"
    name: str           # e.g. "삼성전자"
    market: str         # "KOSPI" | "KOSDAQ" | "KONEX"
    sector: Optional[str] = None


class DataSource(ABC):
    """
    Contract that every data source implementation must follow.

    All OHLCV DataFrames returned by implementations MUST have:
      - Index: pandas DatetimeIndex (named 'date'), tz-naive, daily frequency
      - Columns (in this exact order): ['open', 'high', 'low', 'close', 'volume']
      - dtypes: int64 for prices/volume (KRX prices are integer KRW)

    This normalization is enforced by `_normalize_ohlcv()` below — implementations
    should call it before returning.
    """

    # Canonical schema — single source of truth
    OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier for this source, e.g. 'pykrx', 'fdr', 'mock'."""

    @abstractmethod
    def list_tickers(self, market: Optional[str] = None) -> list[TickerInfo]:
        """
        Return the full universe of tickers, optionally filtered by market.
        Used to populate the ticker master table.
        """

    @abstractmethod
    def get_ohlcv(
        self,
        code: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """
        Return daily OHLCV for `code` from `start` to `end` (both inclusive).
        Must return a DataFrame conforming to the schema in the class docstring.
        Returns an empty DataFrame (with correct columns) if no data.
        """

    def is_available(self) -> bool:
        """
        Lightweight check: can this source actually be reached?
        Default implementation tries to list 1 ticker. Subclasses may override
        with something cheaper.
        """
        try:
            tickers = self.list_tickers()
            return len(tickers) > 0
        except Exception:
            return False

    # ---- helpers for implementations ----
    @classmethod
    def _normalize_ohlcv(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Coerce a raw DataFrame into the canonical schema.
        Implementations should call this on their output.
        """
        if df is None or df.empty:
            empty = pd.DataFrame(columns=cls.OHLCV_COLUMNS)
            empty.index = pd.DatetimeIndex([], name="date")
            return empty

        out = df.copy()

        # Ensure DatetimeIndex named 'date'
        if not isinstance(out.index, pd.DatetimeIndex):
            out.index = pd.to_datetime(out.index)
        out.index = out.index.tz_localize(None) if out.index.tz is not None else out.index
        out.index.name = "date"

        # Ensure columns exist and ordering
        missing = set(cls.OHLCV_COLUMNS) - set(out.columns)
        if missing:
            raise ValueError(f"OHLCV missing columns: {missing}")
        out = out[cls.OHLCV_COLUMNS]

        # Cast to int64 (KRX prices are integer won)
        for col in cls.OHLCV_COLUMNS:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0).astype("int64")

        # Sort ascending by date, drop duplicates (keep last)
        out = out[~out.index.duplicated(keep="last")].sort_index()
        return out
