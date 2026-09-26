"""Session state management and cross-page synchronization."""

from typing import Any, Optional
import streamlit as st

DEFAULT_SESSION_VALUES = {
    "selected_ticker": "PETR4",
    "selected_statement": "DRE",
    "selected_frequency": "annual",
    "selected_scale": "millions",
    "show_yoy": True,
    "selected_period": "1A",
    "price_interval": "daily",
    "chart_type": "candlestick",
}


def init_session_state() -> None:
    """Initialize default session state keys if not already present."""
    for key, default_val in DEFAULT_SESSION_VALUES.items():
        if key not in st.session_state:
            st.session_state[key] = default_val


def get_selected_ticker() -> str:
    """Get currently active ticker from session state."""
    init_session_state()
    return st.session_state.get("selected_ticker", "PETR4")


def set_selected_ticker(ticker: str) -> None:
    """Update currently active ticker in session state."""
    if ticker:
        st.session_state["selected_ticker"] = ticker.upper().strip()
