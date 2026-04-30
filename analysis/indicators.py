"""
Technical indicators module.

Calculates common indicators (MA, RSI, MACD, Bollinger Bands) from OHLCV data.
All functions consume canonical-schema DataFrames from PriceRepository.
"""
from __future__ import annotations

import pandas as pd


def add_moving_averages(df: pd.DataFrame, periods: list[int] = None) -> pd.DataFrame:
    """
    Add MA columns to OHLCV DataFrame.
    
    Args:
        df: OHLCV DataFrame (canonical schema)
        periods: list of MA periods (default: [5, 20, 60])
    
    Returns:
        DataFrame with added columns: MA5, MA20, MA60, ...
    """
    if periods is None:
        periods = [5, 20, 60]
    
    result = df.copy()
    for period in periods:
        result[f"MA{period}"] = result["close"].rolling(period).mean()
    return result


def add_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """
    Add RSI column (Relative Strength Index).
    
    Args:
        df: OHLCV DataFrame
        period: RSI period (default: 14)
    
    Returns:
        DataFrame with added column: RSI
    """
    result = df.copy()
    delta = result["close"].diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    
    # Avoid division by zero
    rs = gain / loss.replace(0, 1e-10)
    result["RSI"] = 100 - (100 / (1 + rs))
    return result


def add_macd(
    df: pd.DataFrame,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> pd.DataFrame:
    """
    Add MACD columns (Moving Average Convergence Divergence).
    
    Args:
        df: OHLCV DataFrame
        fast: fast EMA period
        slow: slow EMA period
        signal: signal line period
    
    Returns:
        DataFrame with added columns: MACD, MACD_Signal, MACD_Hist
    """
    result = df.copy()
    ema_fast = result["close"].ewm(span=fast, adjust=False).mean()
    ema_slow = result["close"].ewm(span=slow, adjust=False).mean()
    
    result["MACD"] = ema_fast - ema_slow
    result["MACD_Signal"] = result["MACD"].ewm(span=signal, adjust=False).mean()
    result["MACD_Hist"] = result["MACD"] - result["MACD_Signal"]
    return result


def add_bollinger_bands(
    df: pd.DataFrame,
    period: int = 20,
    num_std: float = 2.0,
) -> pd.DataFrame:
    """
    Add Bollinger Bands columns.
    
    Args:
        df: OHLCV DataFrame
        period: MA period for middle band
        num_std: number of standard deviations
    
    Returns:
        DataFrame with added columns: BB_Upper, BB_Middle, BB_Lower
    """
    result = df.copy()
    result["BB_Middle"] = result["close"].rolling(period).mean()
    std = result["close"].rolling(period).std()
    result["BB_Upper"] = result["BB_Middle"] + (num_std * std)
    result["BB_Lower"] = result["BB_Middle"] - (num_std * std)
    return result


def add_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all common indicators at once.
    
    Returns DataFrame with columns:
        MA5, MA20, MA60, RSI, MACD, MACD_Signal, MACD_Hist,
        BB_Upper, BB_Middle, BB_Lower
    """
    result = df.copy()
    result = add_moving_averages(result, [5, 20, 60])
    result = add_rsi(result, 14)
    result = add_macd(result, 12, 26, 9)
    result = add_bollinger_bands(result, 20, 2.0)
    return result


def get_ma_trend(df: pd.DataFrame) -> str:
    """
    Determine MA alignment trend from latest data.
    
    Returns:
        "정배열" (bullish) if MA5 > MA20 > MA60
        "역배열" (bearish) if MA5 < MA20 < MA60
        "혼조" (mixed) otherwise
    """
    if df.empty or len(df) < 60:
        return "데이터 부족"
    
    latest = df.iloc[-1]
    
    # Check if all MA columns exist
    if not all(col in df.columns for col in ["MA5", "MA20", "MA60"]):
        return "지표 없음"
    
    ma5 = latest["MA5"]
    ma20 = latest["MA20"]
    ma60 = latest["MA60"]
    
    # Handle NaN values
    if pd.isna(ma5) or pd.isna(ma20) or pd.isna(ma60):
        return "계산중"
    
    if ma5 > ma20 > ma60:
        return "정배열"
    elif ma5 < ma20 < ma60:
        return "역배열"
    else:
        return "혼조"


def get_summary_stats(df: pd.DataFrame) -> dict:
    """
    Calculate summary statistics from OHLCV+indicators DataFrame.
    
    Returns dict with:
        close, change_pct, high_52w, low_52w, avg_volume, volume_ratio,
        rsi, ma_trend
    """
    if df.empty or len(df) < 2:
        return {}
    
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else latest
    
    change_pct = round((latest["close"] - prev["close"]) / prev["close"] * 100, 2)
    
    return {
        "close": int(latest["close"]),
        "change_pct": change_pct,
        "high_52w": int(df["high"].max()),
        "low_52w": int(df["low"].min()),
        "avg_volume": int(df["volume"].mean()),
        "volume_ratio": round(latest["volume"] / df["volume"].mean(), 2) if df["volume"].mean() > 0 else 0,
        "rsi": round(float(latest["RSI"]), 1) if "RSI" in df.columns and not pd.isna(latest["RSI"]) else None,
        "ma_trend": get_ma_trend(df),
    }
