"""
pykrx-based data source.

pykrx scrapes KRX's public data pages directly. It returns Korean column names
(시가/고가/저가/종가/거래량) which we rename to the canonical schema.

Note: pykrx requires network access to data.krx.co.kr, which is generally
available from Korean networks and Streamlit Cloud, but may be blocked in
some restricted environments (corporate networks, certain cloud regions).
"""
from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd

from .base import DataSource, TickerInfo


# Korean column name -> canonical name
_OHLCV_RENAME = {
    "시가": "open",
    "고가": "high",
    "저가": "low",
    "종가": "close",
    "거래량": "volume",
}

_MARKETS = ("KOSPI", "KOSDAQ", "KONEX")


class PykrxDataSource(DataSource):
    """Primary data source — uses pykrx to pull from KRX."""

    @property
    def name(self) -> str:
        return "pykrx"

    def list_tickers(self, market: Optional[str] = None) -> list[TickerInfo]:
        # Lazy import — keeps import-time cheap and lets the app start even
        # if pykrx is missing (other sources can still work).
        from pykrx import stock

        target_markets = [market] if market else list(_MARKETS)
        today = date.today().strftime("%Y%m%d")

        results: list[TickerInfo] = []
        for mkt in target_markets:
            codes = stock.get_market_ticker_list(today, market=mkt)
            for code in codes:
                try:
                    nm = stock.get_market_ticker_name(code)
                except Exception:
                    nm = code
                results.append(TickerInfo(code=code, name=nm, market=mkt))
        return results

    def get_ohlcv(self, code: str, start: date, end: date) -> pd.DataFrame:
        from pykrx import stock

        s = start.strftime("%Y%m%d")
        e = end.strftime("%Y%m%d")
        raw = stock.get_market_ohlcv(s, e, code)

        if raw is None or raw.empty:
            return self._normalize_ohlcv(pd.DataFrame())

        # pykrx returns Korean column names; rename to canonical
        df = raw.rename(columns=_OHLCV_RENAME)
        # pykrx may include 등락률 etc. — keep only OHLCV
        df = df[[c for c in self.OHLCV_COLUMNS if c in df.columns]]
        return self._normalize_ohlcv(df)
