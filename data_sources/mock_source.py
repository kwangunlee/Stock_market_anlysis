"""
Mock data source — generates deterministic fake OHLCV using a random walk
seeded from the ticker code. Useful for:
  - Offline development (no network)
  - Unit tests
  - Demoing the UI without hitting real APIs
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from .base import DataSource, TickerInfo


_FAKE_TICKERS: list[TickerInfo] = [
    TickerInfo("005930", "삼성전자", "KOSPI", "전기전자"),
    TickerInfo("000660", "SK하이닉스", "KOSPI", "전기전자"),
    TickerInfo("035420", "NAVER", "KOSPI", "서비스업"),
    TickerInfo("035720", "카카오", "KOSPI", "서비스업"),
    TickerInfo("005380", "현대차", "KOSPI", "운수장비"),
    TickerInfo("051910", "LG화학", "KOSPI", "화학"),
    TickerInfo("207940", "삼성바이오로직스", "KOSPI", "의약품"),
    TickerInfo("068270", "셀트리온", "KOSPI", "의약품"),
    TickerInfo("373220", "LG에너지솔루션", "KOSPI", "전기전자"),
    TickerInfo("247540", "에코프로비엠", "KOSDAQ", "전기전자"),
    TickerInfo("086520", "에코프로", "KOSDAQ", "화학"),
    TickerInfo("091990", "셀트리온헬스케어", "KOSDAQ", "의약품"),
]


class MockDataSource(DataSource):
    """Deterministic synthetic data source for offline use."""

    @property
    def name(self) -> str:
        return "mock"

    def list_tickers(self, market: Optional[str] = None) -> list[TickerInfo]:
        if market is None:
            return list(_FAKE_TICKERS)
        return [t for t in _FAKE_TICKERS if t.market == market.upper()]

    def get_ohlcv(self, code: str, start: date, end: date) -> pd.DataFrame:
        # Generate business-day index in [start, end]
        idx = pd.bdate_range(start=start, end=end, name="date")
        n = len(idx)
        if n == 0:
            return self._normalize_ohlcv(pd.DataFrame())

        # Seed RNG deterministically from code so the same ticker always
        # yields the same series — important for testing.
        seed = sum(ord(c) for c in code) % (2**32)
        rng = np.random.default_rng(seed)

        # Geometric random walk for closes
        base = 50_000 + (seed % 100_000)
        returns = rng.normal(loc=0.0005, scale=0.02, size=n)
        closes = base * np.cumprod(1 + returns)

        # Synthesize OHLV around close
        intraday_vol = rng.uniform(0.005, 0.025, size=n)
        highs = closes * (1 + intraday_vol)
        lows = closes * (1 - intraday_vol)
        # open is yesterday's close (with first day = close)
        opens = np.concatenate([[closes[0]], closes[:-1]])
        volumes = rng.integers(low=100_000, high=5_000_000, size=n)

        df = pd.DataFrame(
            {
                "open": opens,
                "high": highs,
                "low": lows,
                "close": closes,
                "volume": volumes,
            },
            index=idx,
        )
        return self._normalize_ohlcv(df)

    def is_available(self) -> bool:
        return True  # Mock is always available
