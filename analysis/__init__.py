"""
Analysis layer — technical indicators and chart generation.

All analysis functions consume canonical-schema DataFrames from PriceRepository,
so they're decoupled from the data source.
"""
from .indicators import (
    add_all_indicators,
    add_bollinger_bands,
    add_macd,
    add_moving_averages,
    add_rsi,
    get_ma_trend,
    get_summary_stats,
)
from .charting import create_stock_chart, create_simple_chart

__all__ = [
    "add_all_indicators",
    "add_bollinger_bands",
    "add_macd",
    "add_moving_averages",
    "add_rsi",
    "get_ma_trend",
    "get_summary_stats",
    "create_stock_chart",
    "create_simple_chart",
]
