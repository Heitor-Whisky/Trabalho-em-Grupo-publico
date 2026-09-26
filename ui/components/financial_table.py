"""Reusable Financial Table component for displaying accounting statement matrices."""

from typing import Any, Dict, Optional
import pandas as pd
import streamlit as st

from ui.components.export_widget import render_export_buttons
from ui.utils.formatting import format_brazilian_number, format_percent


def render_financial_table(
    matrix_result: Dict[str, Any],
    show_export: bool = True,
    account_search: Optional[str] = None,
) -> None:
    """Format and render pivoted statement matrix with hierarchical indentation and YoY."""
    if not matrix_result or matrix_result.get("is_empty"):
        st.info("Nenhum dado contábil disponível para os parâmetros selecionados.")
        return

    df = matrix_result["data"].copy()
    periods = matrix_result["periods"]
    yoy_col = matrix_result.get("yoy_col")
    scale_label = matrix_result.get("scale_label", "")

    # Apply account search filter if provided
    if account_search:
        q = account_search.strip().upper()
        df = df[
            df["account_code"].str.upper().str.contains(q, na=False, regex=False)
            | df["account_name"].str.upper().str.contains(q, na=False, regex=False)
        ]

    if df.empty:
        st.warning("Nenhuma conta contábil corresponde ao termo de busca informado.")
        return

    # Create formatted copy for display
    display_df = pd.DataFrame()

    # Indent account name based on hierarchy level
    def format_account_name(row):
        level = row.get("level", 0)
        indent = "  " * int(level)
        return f"{indent}{row['account_name']}"

    display_df["Código"] = df["account_code"]
    display_df["Descrição da Conta"] = df.apply(format_account_name, axis=1)

    for p in periods:
        display_df[f"{p} ({scale_label})"] = df[p].apply(
            lambda v: format_brazilian_number(v, decimals=2, parens_for_negative=True)
        )

    if yoy_col and yoy_col in df.columns:
        display_df[yoy_col] = df[yoy_col].apply(
            lambda v: format_percent(v, decimals=2, show_sign=True)
        )

    # Render interactive dataframe
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        height=min(600, 38 * (len(display_df) + 1)),
    )

    if show_export:
        stmt = matrix_result.get("statement_type", "DEMO")
        ticker = matrix_result.get("ticker", "CIA")
        render_export_buttons(
            df=df[matrix_result["ordered_cols"]],
            filename_prefix=f"{ticker}_{stmt}_{matrix_result.get('frequency', 'anual')}",
            label="Exportar valores numéricos (na escala selecionada):",
        )
