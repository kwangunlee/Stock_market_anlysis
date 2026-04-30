"""
Streamlit entry point — for now, a "Data Module" admin/demo page.

This page exercises the data pipeline end-to-end so we can verify
on the user's local machine (or Streamlit Cloud) that:
  1. A real data source is reachable
  2. Initial load works
  3. Incremental update works
  4. Stored data reads back correctly

Future pages (search, favorites, charts) will live in app/pages/ and
share the same core/ services.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

# Allow running as `streamlit run app/main.py` from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import (  # noqa: E402
    PriceRepository,
    PriceSyncService,
    TickerRepository,
    init_db,
)
from data_sources import get_data_source  # noqa: E402

st.set_page_config(page_title="Stock Watch — Data Module", layout="wide")


# ---------- shared services (cached) ----------
@st.cache_resource
def bootstrap():
    init_db()
    source = get_data_source("auto")
    price_repo = PriceRepository()
    ticker_repo = TickerRepository()
    sync = PriceSyncService(source, price_repo)
    return source, price_repo, ticker_repo, sync


source, price_repo, ticker_repo, sync = bootstrap()


# ---------- header ----------
st.title("📈 Stock Watch")
st.caption("한국 주식 데이터 분석 시스템")

# Navigation hint
st.info("💡 **왼쪽 사이드바**에서 **📊 Chart** 페이지로 이동하여 기술적 분석 차트를 확인하세요!")

with st.sidebar:
    st.subheader("Data source")
    st.metric("Active source", source.name)
    if source.name == "mock":
        st.warning(
            "Currently using **mock data** (synthetic, for offline dev).\n\n"
            "On your local machine or Streamlit Cloud, pykrx or "
            "FinanceDataReader should connect and replace this automatically."
        )
    st.markdown(
        f"- Tickers in master DB: **{ticker_repo.count():,}**\n"
        f"- Price rows stored: **{price_repo.row_count():,}**"
    )


# ---------- ticker master sync ----------
st.subheader("1. Ticker master")
st.write(
    "Pulls the universe of listed stocks (code, name, market) and stores them "
    "locally. Run this once — and again whenever new listings happen."
)

col_a, col_b = st.columns([1, 3])
with col_a:
    if st.button("🔄 Sync ticker master", use_container_width=True):
        with st.spinner("Fetching ticker list…"):
            tickers = source.list_tickers()
            n = ticker_repo.upsert_many(tickers)
        st.success(f"Stored {n:,} tickers from `{source.name}`.")
        st.rerun()

with col_b:
    if ticker_repo.count() > 0:
        sample = ticker_repo.list_all()[:8]
        st.dataframe(
            pd.DataFrame(
                [{"code": t.code, "name": t.name, "market": t.market} for t in sample]
            ),
            hide_index=True,
            use_container_width=True,
        )

st.divider()


# ---------- per-ticker sync ----------
st.subheader("2. Price data — initial load & incremental update")
st.write(
    "**First time**: pulls multi-year history. **Subsequent runs**: only fetches "
    "from the last stored date to today (incremental, idempotent)."
)

c1, c2, c3 = st.columns([2, 1, 1])
with c1:
    code = st.text_input("Ticker code", value="005930", help="e.g. 005930 (Samsung)")
with c2:
    lookback = st.number_input("Initial lookback (years)", 1, 10, 5)
with c3:
    st.write("")
    st.write("")
    do_initial = st.button("📥 Initial load", use_container_width=True)
    do_update = st.button("⚡ Update", use_container_width=True)

if do_initial:
    with st.spinner(f"Loading {lookback}y of {code}…"):
        result = sync.initial_load(code, lookback_years=int(lookback))
    if result.success:
        st.success(f"Wrote {result.rows_written:,} rows for {code}.")
    else:
        st.error(f"Failed: {result.error}")

if do_update:
    with st.spinner(f"Updating {code} to today…"):
        result = sync.update(code)
    if result.success:
        st.success(f"Updated {code} — {result.rows_written:,} rows touched.")
    else:
        st.error(f"Failed: {result.error}")


# ---------- show what's stored ----------
stored = price_repo.get_ohlcv(code)
if not stored.empty:
    st.markdown(f"**Stored data for {code}** — {len(stored):,} rows, "
                f"{stored.index.min().date()} → {stored.index.max().date()}")

    latest = stored.tail(1).iloc[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Latest close", f"{int(latest['close']):,}")
    m2.metric("Latest volume", f"{int(latest['volume']):,}")
    m3.metric("Period high", f"{int(stored['high'].max()):,}")
    m4.metric("Period low", f"{int(stored['low'].min()):,}")

    # Tiny preview chart — full charting module comes later
    st.line_chart(stored["close"], height=200)

    with st.expander("Raw OHLCV (last 30 rows)"):
        st.dataframe(stored.tail(30), use_container_width=True)
else:
    st.info(f"No data stored for {code} yet. Click **Initial load** above.")
