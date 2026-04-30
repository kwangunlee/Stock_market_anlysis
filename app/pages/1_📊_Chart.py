"""
Chart analysis page — interactive stock chart with technical indicators.

Shows candlestick + MA + Bollinger Bands + Volume + RSI + MACD.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from analysis import add_all_indicators, create_stock_chart, get_summary_stats  # noqa: E402
from core import PriceRepository, PriceSyncService, TickerRepository  # noqa: E402
from data_sources import get_data_source  # noqa: E402


st.set_page_config(page_title="차트 분석", layout="wide", page_icon="📊")


# ---------- services ----------
@st.cache_resource
def get_services():
    source = get_data_source("auto")
    price_repo = PriceRepository()
    ticker_repo = TickerRepository()
    sync = PriceSyncService(source, price_repo)
    return source, price_repo, ticker_repo, sync


source, price_repo, ticker_repo, sync = get_services()


# ---------- header ----------
st.title("📊 차트 분석")
st.caption("캔들스틱 + 이동평균 + 볼린저밴드 + RSI + MACD")


# ---------- ticker selection ----------
col1, col2, col3 = st.columns([3, 1, 1])

with col1:
    # Get ticker list from DB
    all_tickers = ticker_repo.list_all()
    
    if not all_tickers:
        st.warning("종목 마스터가 비어있습니다. 먼저 '데이터 모듈' 페이지에서 '🔄 Sync ticker master'를 실행하세요.")
        st.stop()
    
    # Build selectbox options: "코드 - 종목명"
    ticker_options = {f"{t.code} - {t.name}": t.code for t in all_tickers}
    
    selected = st.selectbox(
        "종목 선택",
        options=list(ticker_options.keys()),
        index=0,
        help="종목코드 또는 이름으로 검색 가능"
    )
    
    code = ticker_options[selected]
    ticker_info = ticker_repo.get(code)
    name = ticker_info.name if ticker_info else code

with col2:
    lookback_days = st.number_input(
        "기간 (일)",
        min_value=30,
        max_value=1825,  # 5 years
        value=365,
        step=30,
        help="과거 몇 일치 데이터를 표시할지"
    )

with col3:
    st.write("")
    st.write("")
    if st.button("🔄 최신 데이터 업데이트", use_container_width=True):
        with st.spinner(f"{name} 업데이트 중..."):
            result = sync.update(code)
        if result.success:
            st.success(f"{result.rows_written} rows updated")
            st.rerun()
        else:
            st.error(f"실패: {result.error}")


# ---------- load data ----------
end = date.today()
start = end - timedelta(days=int(lookback_days))

df = price_repo.get_ohlcv(code, start=start, end=end)

if df.empty:
    st.info(f"{name} ({code})의 저장된 데이터가 없습니다. 아래 버튼을 눌러 초기 적재를 진행하세요.")
    
    if st.button("📥 초기 데이터 적재 (5년)", use_container_width=True):
        with st.spinner(f"{name} 데이터 적재 중 (최대 1분 소요)..."):
            result = sync.initial_load(code, lookback_years=5)
        if result.success:
            st.success(f"{result.rows_written:,} rows 저장 완료!")
            st.rerun()
        else:
            st.error(f"실패: {result.error}")
    st.stop()


# ---------- add indicators ----------
df_with_indicators = add_all_indicators(df)
stats = get_summary_stats(df_with_indicators)


# ---------- summary metrics ----------
if stats:
    m1, m2, m3, m4, m5 = st.columns(5)
    
    change_color = "normal" if stats["change_pct"] >= 0 else "inverse"
    
    m1.metric(
        "현재가",
        f"{stats['close']:,}원",
        f"{stats['change_pct']:+.2f}%",
        delta_color=change_color
    )
    m2.metric("52주 최고", f"{stats['high_52w']:,}원")
    m3.metric("52주 최저", f"{stats['low_52w']:,}원")
    m4.metric(
        "RSI",
        f"{stats['rsi']}" if stats['rsi'] else "N/A",
        help="70 이상: 과매수, 30 이하: 과매도"
    )
    m5.metric(
        "MA 정렬",
        stats['ma_trend'],
        help="정배열: 상승 추세, 역배열: 하락 추세"
    )
    
    st.divider()


# ---------- chart ----------
title_suffix = ""
if stats:
    title_suffix = f"{stats['close']:,}원 ({stats['change_pct']:+.2f}%) | RSI {stats['rsi']} | {stats['ma_trend']}"

fig = create_stock_chart(
    df_with_indicators,
    code=code,
    name=name,
    title_suffix=title_suffix
)

st.plotly_chart(fig, use_container_width=True)


# ---------- data table ----------
with st.expander("📋 원본 데이터 (최근 30일)", expanded=False):
    display_df = df_with_indicators.tail(30).copy()
    # Reset index to show date as column
    display_df = display_df.reset_index()
    display_df["date"] = display_df["date"].dt.strftime("%Y-%m-%d")
    
    # Select columns to display
    display_cols = [
        "date", "open", "high", "low", "close", "volume",
        "MA5", "MA20", "MA60", "RSI", "MACD", "MACD_Signal"
    ]
    display_cols = [c for c in display_cols if c in display_df.columns]
    
    st.dataframe(
        display_df[display_cols].sort_values("date", ascending=False),
        hide_index=True,
        use_container_width=True
    )
