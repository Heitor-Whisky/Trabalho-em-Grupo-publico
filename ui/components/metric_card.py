"""Transição: os cartões de indicadores passam a ser st.metric com borda (ui/components/kpi.py); este módulo sai na fase 5."""

from typing import Any, Dict, List, Optional

from ui.components import kpi


def render_metric_card(
    title: str,
    value: str,
    delta: Optional[str] = None,
    delta_positive: Optional[bool] = None,
    subtitle: Optional[str] = None,
) -> None:
    """Delegate to kpi.metric; a neutral delta (delta_positive None) is shown without an arrow."""
    color = "normal" if delta_positive is not None else "off"
    if delta and delta_positive is False and not str(delta).startswith("-"):
        delta = f"-{delta}"
    kpi.metric(str(title), str(value), delta or None, help=subtitle, delta_color=color)


def render_metrics_grid(metrics: List[Dict[str, Any]]) -> None:
    """Render a list of metric dicts across equal-width columns."""
    kpi.metric_row(
        dict(label=m.get("title", ""), value=m.get("value", "N/D"), delta=m.get("delta"), help=m.get("subtitle"),
             delta_color="normal" if m.get("delta_positive") is not None else "off")
        for m in metrics
    )
