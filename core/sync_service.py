"""
Price sync service.

Orchestrates the data-source -> repository pipeline:

  - initial_load(code, lookback_years=5)
      Fetches a long history once. Used the first time a user looks at
      a ticker (or via "warm cache" tooling).

  - update(code)
      Incremental: fetches from (last_stored_date + 1) to today and appends.
      This is what runs frequently (e.g. once a day, or on demand from the
      UI for "near real-time" updates).

  - update_many(codes) / update_favorites()
      Bulk variants used by the UI.

Design notes:
  - Idempotent: re-running update() on the same day is safe (UPSERT).
  - Resilient: failure on one ticker doesn't abort the batch — collected
    into a SyncReport for the UI.
  - Source-agnostic: receives a DataSource, doesn't know/care which one.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable

from data_sources.base import DataSource

from .price_repository import PriceRepository

log = logging.getLogger(__name__)


@dataclass
class SyncResult:
    code: str
    rows_written: int = 0
    success: bool = True
    error: str | None = None


@dataclass
class SyncReport:
    results: list[SyncResult] = field(default_factory=list)

    @property
    def total_rows(self) -> int:
        return sum(r.rows_written for r in self.results)

    @property
    def successes(self) -> list[SyncResult]:
        return [r for r in self.results if r.success]

    @property
    def failures(self) -> list[SyncResult]:
        return [r for r in self.results if not r.success]

    def add(self, r: SyncResult) -> None:
        self.results.append(r)


class PriceSyncService:
    def __init__(
        self,
        source: DataSource,
        repo: PriceRepository,
    ):
        self.source = source
        self.repo = repo

    # ---------- initial load ----------
    def initial_load(self, code: str, lookback_years: int = 5) -> SyncResult:
        """
        Pull `lookback_years` of history. Idempotent — UPSERT means re-running
        won't duplicate rows.
        """
        end = date.today()
        start = end - timedelta(days=365 * lookback_years)
        return self._fetch_and_store(code, start, end)

    # ---------- incremental update ----------
    def update(self, code: str) -> SyncResult:
        """
        Fetch from (last_stored_date) to today. We re-fetch the last stored
        day too so any in-day correction (e.g. closing price published later)
        is picked up.

        If nothing is stored yet, falls back to initial_load.
        """
        latest = self.repo.latest_stored_date(code)
        if latest is None:
            return self.initial_load(code)

        end = date.today()
        if latest >= end:
            # Already up to date for today; still re-fetch today to capture
            # late-arriving updates (e.g. after-close adjustments).
            start = end
        else:
            start = latest  # re-fetch from latest stored day

        if start > end:
            return SyncResult(code=code, rows_written=0, success=True)

        return self._fetch_and_store(code, start, end)

    # ---------- bulk ----------
    def update_many(self, codes: Iterable[str]) -> SyncReport:
        report = SyncReport()
        for code in codes:
            try:
                report.add(self.update(code))
            except Exception as e:  # belt-and-suspenders; _fetch_and_store catches too
                log.exception("update failed for %s", code)
                report.add(SyncResult(code=code, success=False, error=str(e)))
        return report

    # ---------- internal ----------
    def _fetch_and_store(self, code: str, start: date, end: date) -> SyncResult:
        try:
            df = self.source.get_ohlcv(code, start, end)
            n = self.repo.upsert_ohlcv(code, df)
            return SyncResult(code=code, rows_written=n, success=True)
        except Exception as e:
            log.exception("fetch failed for %s [%s ~ %s]", code, start, end)
            return SyncResult(code=code, success=False, error=str(e))
