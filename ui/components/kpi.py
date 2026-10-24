"""Indicadores em cartões (st.metric com borda); os valores já chegam formatados em pt-BR (ui/utils/formatting.py)."""
from __future__ import annotations

from typing import Any, Iterable, Optional

import streamlit as st


def _plain(text: Any) -> Any:
    """st.metric renders Markdown: two "R$" in one value would become a formula, so the dollar signs are escaped."""
    return text.replace("$", "\\$") if isinstance(text, str) else text


def metric(label: str, value: Any, delta: Any = None, help: Optional[str] = None, delta_color: str = "normal",
           delta_description: Optional[str] = None) -> None:
    st.metric(_plain(label), _plain(value), _plain(delta), help=help, delta_color=delta_color, delta_description=delta_description,
              border=True, height="stretch")


def metric_row(items: Iterable[dict]) -> None:
    """Uma linha de cartões de mesma altura; cada item tem label, value e, opcionalmente, delta, help, delta_color e delta_description."""
    items = [i for i in items if i]
    if not items:
        return
    for column, item in zip(st.columns(len(items)), items):
        with column:
            metric(**item)
