"""
Data source factory.

Resolution order when source='auto':
  1. pykrx  (KRX official, primary)
  2. fdr    (FinanceDataReader, fallback)
  3. mock   (always works, last resort)

The factory probes each source with `is_available()` and picks the first
that works. This makes the app resilient: it just runs, and the user can
override via `STOCK_APP_DATA_SOURCE` env var or settings.toml.
"""
from __future__ import annotations

import logging
import os
from typing import Literal

from .base import DataSource

log = logging.getLogger(__name__)

SourceName = Literal["auto", "pykrx", "fdr", "mock"]


def get_data_source(source: SourceName | str = "auto") -> DataSource:
    """
    Return a working DataSource instance.

    `source`:
      - 'auto'  : probe in order pykrx → fdr → mock and return first working
      - 'pykrx' : force pykrx (raises if unavailable)
      - 'fdr'   : force FinanceDataReader (raises if unavailable)
      - 'mock'  : force mock data
    """
    # env var override (handy for Streamlit Cloud secrets)
    env_override = os.environ.get("STOCK_APP_DATA_SOURCE")
    if env_override and source == "auto":
        source = env_override.lower()

    if source == "pykrx":
        from .pykrx_source import PykrxDataSource
        return PykrxDataSource()

    if source == "fdr":
        from .fdr_source import FdrDataSource
        return FdrDataSource()

    if source == "mock":
        from .mock_source import MockDataSource
        return MockDataSource()

    if source == "auto":
        # Try pykrx
        try:
            from .pykrx_source import PykrxDataSource
            src = PykrxDataSource()
            if src.is_available():
                log.info("Using data source: pykrx")
                return src
        except Exception as e:
            log.warning("pykrx unavailable: %s", e)

        # Try FDR
        try:
            from .fdr_source import FdrDataSource
            src = FdrDataSource()
            if src.is_available():
                log.info("Using data source: fdr")
                return src
        except Exception as e:
            log.warning("fdr unavailable: %s", e)

        # Last resort
        from .mock_source import MockDataSource
        log.warning("Falling back to mock data source — no real data available")
        return MockDataSource()

    raise ValueError(f"Unknown data source: {source}")
