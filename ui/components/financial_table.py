"""Tabela das demonstrações contábeis: contas com recuo pela hierarquia e valores numéricos (ordenáveis) na escala escolhida."""

from typing import Any, Dict, Optional
import streamlit as st

from ui.components.export_widget import render_export_buttons

FIGURE_SPACE = " "  # keeps the indentation of the account tree visible in the table


def render_financial_table(
    matrix_result: Dict[str, Any],
    show_export: bool = True,
    account_search: Optional[str] = None,
) -> None:
    """Render the pivoted statement matrix with hierarchical indentation and the year-over-year change."""
    if not matrix_result or matrix_result.get("is_empty"):
        st.info("Nenhum dado contábil disponível para os parâmetros selecionados.")
        return

    df = matrix_result["data"].copy()
    periods = matrix_result["periods"]
    yoy_col = matrix_result.get("yoy_col")
    scale_label = matrix_result.get("scale_label", "")

    if account_search:
        q = account_search.strip().upper()
        df = df[
            df["account_code"].str.upper().str.contains(q, na=False, regex=False)
            | df["account_name"].str.upper().str.contains(q, na=False, regex=False)
        ]

    if df.empty:
        st.warning("Nenhuma conta contábil corresponde ao termo de busca informado.")
        return

    display = df[["account_code"]].rename(columns={"account_code": "Código"})
    levels = df["level"].fillna(0).astype(int) if "level" in df.columns else [0] * len(df)
    display["Conta"] = [FIGURE_SPACE * 2 * level + str(name) for level, name in zip(levels, df["account_name"])]
    config = {"Código": st.column_config.TextColumn(width="small"), "Conta": st.column_config.TextColumn(width="large")}
    for p in periods:
        display[p] = df[p].astype(float)
        config[p] = st.column_config.NumberColumn(f"{p} · {scale_label}" if scale_label else str(p), format="localized")
    if yoy_col and yoy_col in df.columns:
        display[yoy_col] = df[yoy_col].astype(float)
        config[yoy_col] = st.column_config.NumberColumn(yoy_col, format="%+.2f%%", help="Variação percentual entre os dois últimos períodos")

    st.dataframe(
        display,
        hide_index=True,
        column_config=config,
        height=min(600, 38 * (len(display) + 1)),
        alt=f"Demonstração {matrix_result.get('statement_type', '')} de {matrix_result.get('ticker', '')}",
    )

    if show_export:
        stmt = matrix_result.get("statement_type", "DEMO")
        ticker = matrix_result.get("ticker", "CIA")
        render_export_buttons(
            df=df[matrix_result["ordered_cols"]],
            filename_prefix=f"{ticker}_{stmt}_{matrix_result.get('frequency', 'anual')}",
            label="Valores numéricos na escala selecionada:",
        )
