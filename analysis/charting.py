"""
Plotly chart builders for stock price visualization.

Creates interactive charts with candlestick, volume, and technical indicators.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def create_stock_chart(
    df: pd.DataFrame,
    code: str,
    name: str = "",
    title_suffix: str = "",
) -> go.Figure:
    """
    Create 4-panel interactive stock chart.
    
    Panels:
      1. Candlestick + MA + Bollinger Bands
      2. Volume
      3. RSI
      4. MACD
    
    Args:
        df: OHLCV DataFrame with indicators (from add_all_indicators)
        code: ticker code
        name: company name (optional)
        title_suffix: additional info for title (e.g. current price/change)
    
    Returns:
        Plotly Figure object
    """
    if df.empty:
        # Return empty figure with message
        fig = go.Figure()
        fig.add_annotation(
            text="데이터 없음",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=20, color="gray")
        )
        return fig
    
    # Prepare data
    chart_df = df.copy()
    
    # Date formatting for display
    if not isinstance(chart_df.index, pd.DatetimeIndex):
        chart_df.index = pd.to_datetime(chart_df.index)
    
    # Build title
    title_parts = []
    if name:
        title_parts.append(name)
    title_parts.append(f"({code.zfill(6)})")
    if title_suffix:
        title_parts.append(title_suffix)
    title = " ".join(title_parts)
    
    # Create subplots
    fig = make_subplots(
        rows=4, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.45, 0.15, 0.20, 0.20],
        subplot_titles=[
            "가격 · 이동평균 · 볼린저밴드",
            "거래량",
            "RSI (14)",
            "MACD (12,26,9)"
        ]
    )
    
    # ── Panel 1: Candlestick + MA + Bollinger Bands ──
    fig.add_trace(
        go.Candlestick(
            x=chart_df.index,
            open=chart_df["open"],
            high=chart_df["high"],
            low=chart_df["low"],
            close=chart_df["close"],
            name="OHLC",
            increasing_line_color="#ef4444",
            decreasing_line_color="#3b82f6",
            increasing_fillcolor="#ef4444",
            decreasing_fillcolor="#3b82f6",
        ),
        row=1, col=1
    )
    
    # Moving averages
    if "MA5" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["MA5"],
                name="MA5",
                line=dict(color="#fbbf24", width=1)
            ),
            row=1, col=1
        )
    
    if "MA20" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["MA20"],
                name="MA20",
                line=dict(color="#f472b6", width=1)
            ),
            row=1, col=1
        )
    
    if "MA60" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["MA60"],
                name="MA60",
                line=dict(color="#34d399", width=1)
            ),
            row=1, col=1
        )
    
    # Bollinger Bands
    if "BB_Upper" in chart_df.columns and "BB_Lower" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["BB_Upper"],
                name="BB상단",
                line=dict(color="rgba(148,163,184,0.5)", width=1, dash="dash")
            ),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["BB_Lower"],
                name="BB하단",
                line=dict(color="rgba(148,163,184,0.5)", width=1, dash="dash"),
                fill="tonexty",
                fillcolor="rgba(148,163,184,0.07)"
            ),
            row=1, col=1
        )
    
    # ── Panel 2: Volume ──
    colors = [
        "#ef4444" if c >= o else "#3b82f6"
        for c, o in zip(chart_df["close"], chart_df["open"])
    ]
    fig.add_trace(
        go.Bar(
            x=chart_df.index,
            y=chart_df["volume"],
            name="거래량",
            marker_color=colors,
            opacity=0.7
        ),
        row=2, col=1
    )
    
    # ── Panel 3: RSI ──
    if "RSI" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["RSI"],
                name="RSI",
                line=dict(color="#a78bfa", width=1.5)
            ),
            row=3, col=1
        )
        # Overbought/oversold lines
        fig.add_hline(
            y=70, line_dash="dash", line_color="#ef4444",
            annotation_text="과매수 70",
            row=3, col=1
        )
        fig.add_hline(
            y=30, line_dash="dash", line_color="#3b82f6",
            annotation_text="과매도 30",
            row=3, col=1
        )
    
    # ── Panel 4: MACD ──
    if "MACD_Hist" in chart_df.columns:
        hist_colors = [
            "rgba(239,68,68,0.5)" if v >= 0 else "rgba(59,130,246,0.5)"
            for v in chart_df["MACD_Hist"]
        ]
        fig.add_trace(
            go.Bar(
                x=chart_df.index, y=chart_df["MACD_Hist"],
                name="히스토그램",
                marker_color=hist_colors
            ),
            row=4, col=1
        )
    
    if "MACD" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["MACD"],
                name="MACD",
                line=dict(color="#f472b6", width=1.5)
            ),
            row=4, col=1
        )
    
    if "MACD_Signal" in chart_df.columns:
        fig.add_trace(
            go.Scatter(
                x=chart_df.index, y=chart_df["MACD_Signal"],
                name="Signal",
                line=dict(color="#fbbf24", width=1.5)
            ),
            row=4, col=1
        )
    
    # ── Layout ──
    fig.update_layout(
        title=dict(text=title, font=dict(size=14)),
        template="plotly_dark",
        height=900,
        showlegend=True,
        legend=dict(
            orientation="h",
            y=1.02,
            x=0.5,
            xanchor="center",
            font=dict(size=10)
        ),
        xaxis_rangeslider_visible=False,
        margin=dict(l=60, r=30, t=80, b=30),
    )
    
    # Y-axis labels
    fig.update_yaxes(title_text="가격", row=1, col=1)
    fig.update_yaxes(title_text="거래량", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    fig.update_yaxes(title_text="MACD", row=4, col=1)
    
    return fig


def create_simple_chart(df: pd.DataFrame, code: str, name: str = "") -> go.Figure:
    """
    Create a simple candlestick chart (1 panel, no indicators).
    Useful for quick preview or when indicators aren't needed.
    """
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(
            text="데이터 없음",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=20, color="gray")
        )
        return fig
    
    title = f"{name} ({code.zfill(6)})" if name else code.zfill(6)
    
    fig = go.Figure()
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            increasing_line_color="#ef4444",
            decreasing_line_color="#3b82f6",
        )
    )
    
    fig.update_layout(
        title=title,
        template="plotly_dark",
        height=500,
        xaxis_rangeslider_visible=False,
        margin=dict(l=40, r=30, t=60, b=30),
    )
    
    return fig
