"""
Integration tests for the data module pipeline.

Uses MockDataSource so tests are fast, deterministic, and don't need network.
Run with:
    cd stock_app && python -m pytest tests/ -v
or just:
    cd stock_app && python tests/test_data_pipeline.py
"""
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

# allow running from the project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import (  # noqa: E402
    PriceRepository,
    PriceSyncService,
    TickerRepository,
    init_db,
)
from data_sources import get_data_source  # noqa: E402
from data_sources.base import DataSource  # noqa: E402
from data_sources.mock_source import MockDataSource  # noqa: E402


class TestDataSourceContract(unittest.TestCase):
    """Every DataSource implementation must conform to the contract."""

    def setUp(self):
        self.source: DataSource = MockDataSource()

    def test_list_tickers_returns_results(self):
        tickers = self.source.list_tickers()
        self.assertGreater(len(tickers), 0)
        self.assertTrue(all(t.code and t.name for t in tickers))

    def test_list_tickers_market_filter(self):
        kospi = self.source.list_tickers(market="KOSPI")
        kosdaq = self.source.list_tickers(market="KOSDAQ")
        self.assertTrue(all(t.market == "KOSPI" for t in kospi))
        self.assertTrue(all(t.market == "KOSDAQ" for t in kosdaq))

    def test_get_ohlcv_canonical_schema(self):
        end = date.today()
        start = end - timedelta(days=30)
        df = self.source.get_ohlcv("005930", start, end)

        # Schema checks
        self.assertEqual(list(df.columns), ["open", "high", "low", "close", "volume"])
        self.assertEqual(df.index.name, "date")
        # All int64
        for col in df.columns:
            self.assertEqual(str(df[col].dtype), "int64")
        # Sorted ascending, no dups
        self.assertTrue(df.index.is_monotonic_increasing)
        self.assertEqual(df.index.duplicated().sum(), 0)
        # Logical: high >= low
        self.assertTrue((df["high"] >= df["low"]).all())

    def test_get_ohlcv_inverted_range(self):
        # start > end — should return empty DF with correct schema
        today = date.today()
        df = self.source.get_ohlcv("005930", today, today - timedelta(days=10))
        self.assertEqual(list(df.columns), ["open", "high", "low", "close", "volume"])
        self.assertEqual(len(df), 0)
        self.assertEqual(df.index.name, "date")

    def test_deterministic(self):
        end = date.today()
        start = end - timedelta(days=30)
        df1 = self.source.get_ohlcv("005930", start, end)
        df2 = self.source.get_ohlcv("005930", start, end)
        self.assertTrue(df1.equals(df2))


class TestRepositoryRoundtrip(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        init_db(self.db_path)
        self.repo = PriceRepository(self.db_path)
        self.source = MockDataSource()

    def tearDown(self):
        self._tmp.cleanup()

    def test_upsert_and_read(self):
        end = date.today()
        start = end - timedelta(days=60)
        df = self.source.get_ohlcv("005930", start, end)

        n = self.repo.upsert_ohlcv("005930", df)
        self.assertEqual(n, len(df))
        self.assertEqual(self.repo.row_count("005930"), len(df))

        readback = self.repo.get_ohlcv("005930")
        self.assertEqual(len(readback), len(df))
        self.assertEqual(list(readback.columns), list(df.columns))
        # Values preserved
        self.assertTrue((readback["close"].values == df["close"].values).all())

    def test_upsert_idempotent(self):
        """Re-running with same data must not duplicate rows."""
        end = date.today()
        start = end - timedelta(days=10)
        df = self.source.get_ohlcv("005930", start, end)

        self.repo.upsert_ohlcv("005930", df)
        self.repo.upsert_ohlcv("005930", df)
        self.assertEqual(self.repo.row_count("005930"), len(df))

    def test_latest_stored_date(self):
        self.assertIsNone(self.repo.latest_stored_date("005930"))
        end = date.today()
        df = self.source.get_ohlcv("005930", end - timedelta(days=10), end)
        self.repo.upsert_ohlcv("005930", df)
        latest = self.repo.latest_stored_date("005930")
        self.assertIsNotNone(latest)
        # latest should be the max business day in df
        self.assertEqual(latest, df.index.max().date())

    def test_range_query(self):
        end = date.today()
        df = self.source.get_ohlcv("005930", end - timedelta(days=30), end)
        self.repo.upsert_ohlcv("005930", df)
        # Query a sub-range
        cutoff = df.index[len(df) // 2].date()
        sub = self.repo.get_ohlcv("005930", start=cutoff)
        self.assertTrue((sub.index.date >= cutoff).all())


class TestSyncService(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        init_db(self.db_path)
        self.repo = PriceRepository(self.db_path)
        self.source = MockDataSource()
        self.svc = PriceSyncService(self.source, self.repo)

    def tearDown(self):
        self._tmp.cleanup()

    def test_initial_load(self):
        result = self.svc.initial_load("005930", lookback_years=1)
        self.assertTrue(result.success)
        self.assertGreater(result.rows_written, 100)  # ~252 trading days/yr

    def test_update_after_initial(self):
        self.svc.initial_load("005930", lookback_years=1)
        first_count = self.repo.row_count("005930")

        # Update should fetch only the latest day (or so) — mostly idempotent
        result = self.svc.update("005930")
        self.assertTrue(result.success)

        # Total rows shouldn't shrink
        self.assertGreaterEqual(self.repo.row_count("005930"), first_count)

    def test_update_without_initial_falls_back(self):
        result = self.svc.update("000660")
        self.assertTrue(result.success)
        self.assertGreater(result.rows_written, 0)

    def test_update_many_resilient(self):
        # Mix of valid and invalid (the mock will still produce data even
        # for unknown codes, so this just verifies the report shape)
        report = self.svc.update_many(["005930", "000660", "035420"])
        self.assertEqual(len(report.results), 3)
        self.assertEqual(len(report.successes), 3)
        self.assertGreater(report.total_rows, 0)


class TestTickerRepository(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        init_db(self.db_path)
        self.repo = TickerRepository(self.db_path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_upsert_and_get(self):
        source = MockDataSource()
        tickers = source.list_tickers()
        n = self.repo.upsert_many(tickers)
        self.assertEqual(n, len(tickers))
        self.assertEqual(self.repo.count(), len(tickers))

        info = self.repo.get("005930")
        self.assertIsNotNone(info)
        self.assertEqual(info.name, "삼성전자")


class TestFactory(unittest.TestCase):
    def test_explicit_mock(self):
        src = get_data_source("mock")
        self.assertEqual(src.name, "mock")

    def test_auto_falls_back(self):
        # In this environment, pykrx and fdr both fail; auto should land on mock
        # (or a working real source if env permits). Either way it should return
        # a usable DataSource.
        src = get_data_source("auto")
        self.assertTrue(src.is_available())


if __name__ == "__main__":
    unittest.main(verbosity=2)
