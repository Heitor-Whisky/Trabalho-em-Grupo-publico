"""Gráficos Plotly das páginas da geração local. As cores de fundo, texto e grade seguem o tema da interface
(st.plotly_chart com o tema do Streamlit, claro ou escuro pelo sistema); só as cores semânticas (alta, baixa, médias) são fixas."""

from typing import Any, Dict, List, Optional
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from ui.utils.formatting import format_brazilian_number

THEME_COLORS = {
    "up": "#10b981",  # Emerald green
    "down": "#ef4444",  # Bright red
    "sma21": "#f59e0b",  # Amber
    "sma50": "#3b82f6",  # Blue
    "sma200": "#8b5cf6",  # Purple
    "volume_up": "rgba(16, 185, 129, 0.4)",
    "volume_down": "rgba(239, 68, 68, 0.4)",
    "bar_primary": "#3b82f6",
    "bar_secondary": "#10b981",
}



def render_candlestick_chart(
    df: pd.DataFrame,
    ticker: str,
    show_volume: bool = True,
    show_sma: bool = True,
) -> None:
    """Render interactive OHLCV Candlestick chart with volume sub-panel."""
    if df.empty:
        st.info("Sem dados de cotação para o período selecionado.")
        return

    # Create subplots: Row 1 = Candlestick (75% height), Row 2 = Volume (25% height)
    if show_volume and "volume" in df.columns:
        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            row_heights=[0.75, 0.25],
        )
    else:
        fig = make_subplots(rows=1, cols=1)

    # Candlestick
    candle = go.Candlestick(
        x=df["date"],
        open=df["open"],
        high=df["high"],
        low=df["low"],
        close=df["close_raw"],
        name=ticker,
        increasing_line_color=THEME_COLORS["up"],
        decreasing_line_color=THEME_COLORS["down"],
    )

    if show_volume and "volume" in df.columns:
        fig.add_trace(candle, row=1, col=1)
    else:
        fig.add_trace(candle)

    # Moving Averages
    if show_sma:
        if "sma_21" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df["date"],
                    y=df["sma_21"],
                    line=dict(color=THEME_COLORS["sma21"], width=1.5),
                    name="Média móvel de 21 períodos",
                ),
                row=1,
                col=1,
            )
        if "sma_50" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df["date"],
                    y=df["sma_50"],
                    line=dict(color=THEME_COLORS["sma50"], width=1.5),
                    name="Média móvel de 50 períodos",
                ),
                row=1,
                col=1,
            )
        if "sma_200" in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df["date"],
                    y=df["sma_200"],
                    line=dict(color=THEME_COLORS["sma200"], width=1.5),
                    name="Média móvel de 200 períodos",
                ),
                row=1,
                col=1,
            )

    # Volume Bars
    if show_volume and "volume" in df.columns:
        vol_colors = [
            THEME_COLORS["volume_up"] if c >= o else THEME_COLORS["volume_down"]
            for c, o in zip(df["close_raw"], df["open"])
        ]
        fig.add_trace(
            go.Bar(
                x=df["date"],
                y=df["volume"],
                marker_color=vol_colors,
                name="Volume financeiro",
                showlegend=False,
            ),
            row=2,
            col=1,
        )

    fig.update_layout(
        title=f"Cotações de {ticker}",
        xaxis_rangeslider_visible=False,
        margin=dict(l=30, r=30, t=40, b=30),
        height=520,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(tickformat="%m/%Y", hoverformat="%d/%m/%Y")  # numeric dates: the month names of Plotly are in English

    if show_volume and "volume" in df.columns:
        fig.update_yaxes(title_text="Preço (R$)", row=1, col=1)
        fig.update_yaxes(title_text="Vol (R$)", row=2, col=1)
    else:
        fig.update_yaxes(title_text="Preço (R$)")

    st.plotly_chart(fig, width="stretch")


def render_statement_evolution_chart(
    periods: List[str],
    values: List[float],
    title: str,
    y_label: str = "R$ Milhões",
    series_name: str = "Valor",
) -> None:
    """Render bar chart of financial statement accounts over time."""
    if not periods or not values:
        return

    colors = [
        THEME_COLORS["up"] if v is not None and v >= 0 else THEME_COLORS["down"]
        for v in values
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                x=periods,
                y=values,
                marker_color=colors,
                name=series_name,
                text=[format_brazilian_number(v, decimals=1) if v is not None else "N/D" for v in values],
                textposition="auto",
            )
        ]
    )

    fig.update_layout(
        title=title,
        margin=dict(l=30, r=30, t=40, b=30),
        height=350,
        yaxis_title=y_label,
        xaxis_type="category",  # periods are labels (2020, 2023, 1T24), not a numeric axis
    )

    st.plotly_chart(fig, width="stretch")
