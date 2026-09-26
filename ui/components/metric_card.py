"""Reusable Metric Card component for headline KPIs."""

from typing import Any, Dict, List, Optional
from html import escape
import streamlit as st


def render_metric_card(
    title: str,
    value: str,
    delta: Optional[str] = None,
    delta_positive: Optional[bool] = None,
    subtitle: Optional[str] = None,
) -> None:
    """Render a styled financial metric card."""
    title, value = escape(str(title)), escape(str(value))
    delta = escape(str(delta)) if delta else None
    subtitle = escape(str(subtitle)) if subtitle else None
    delta_html = ""
    if delta:
        if delta_positive is True:
            css_cls = "delta-positive"
            arrow = "▲ "
        elif delta_positive is False:
            css_cls = "delta-negative"
            arrow = "▼ "
        else:
            css_cls = "delta-neutral"
            arrow = ""
        delta_html = f"<span class='{css_cls}'>{arrow}{delta}</span>"

    sub_html = f"<div class='metric-card-subtitle'>{subtitle}</div>" if subtitle else ""

    html = f"""
    <div class="metric-card">
        <div class="metric-card-title">{title}</div>
        <div class="metric-card-value">{value}</div>
        {f"<div style='margin-top: 4px;'>{delta_html}</div>" if delta_html else ""}
        {sub_html}
    </div>
    """
    st.markdown("\n".join(line.strip() for line in html.splitlines() if line.strip()), unsafe_allow_html=True)


def render_metrics_grid(metrics: List[Dict[str, Any]]) -> None:
    """Render a list of metric dicts across equal-width columns."""
    if not metrics:
        return
    cols = st.columns(len(metrics))
    for col, m in zip(cols, metrics):
        with col:
            render_metric_card(
                title=m.get("title", ""),
                value=m.get("value", "N/D"),
                delta=m.get("delta"),
                delta_positive=m.get("delta_positive"),
                subtitle=m.get("subtitle"),
            )
