"""Botões de download em CSV, Excel e Parquet; cada arquivo é gerado só quando o botão é clicado."""

from typing import Union
import pandas as pd
import polars as pl
import streamlit as st


def render_export_buttons(
    df: Union[pd.DataFrame, pl.DataFrame],
    filename_prefix: str = "dados",
    label: str = "Baixar os dados",
) -> None:
    """Render a row of download buttons; the payloads are built lazily (callables), not on every rerun."""
    if df is None or len(df) == 0:
        return

    from marketdata.services.export_service import ExportService

    pdf = df.to_pandas() if isinstance(df, pl.DataFrame) else df
    st.caption(label)
    with st.container(horizontal=True):
        st.download_button(
            label="Baixar CSV",
            data=lambda: pdf.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
            file_name=f"{filename_prefix}.csv",
            mime="text/csv",
            on_click="ignore",
            icon=":material/csv:",
        )
        st.download_button(
            label="Baixar Excel",
            data=lambda: ExportService.build_multisheet_excel({"Dados": pdf}),
            file_name=f"{filename_prefix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            on_click="ignore",
            icon=":material/table_view:",
        )
        st.download_button(
            label="Baixar Parquet",
            data=lambda: ExportService.build_parquet(df),
            file_name=f"{filename_prefix}.parquet",
            mime="application/octet-stream",
            on_click="ignore",
            icon=":material/inventory_2:",
        )
