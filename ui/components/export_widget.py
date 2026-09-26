"""Reusable Export Widget component offering CSV, Excel, and Parquet downloads."""

import io
from typing import Optional, Union
import pandas as pd
import polars as pl
import streamlit as st


def render_export_buttons(
    df: Union[pd.DataFrame, pl.DataFrame],
    filename_prefix: str = "dados",
    label: str = "Exportar dados:",
) -> None:
    """Render horizontal download buttons for CSV, Excel, and Parquet."""
    if df is None or len(df) == 0:
        return

    # Convert to pandas for standardized export buffers
    pdf = df.to_pandas() if isinstance(df, pl.DataFrame) else df

    # Prepare CSV buffer
    csv_bytes = pdf.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

    from marketdata.services.export_service import ExportService

    excel_bytes = ExportService.build_multisheet_excel({"Dados": pdf})
    parquet_bytes = ExportService.build_parquet(df)

    col_lbl, col_csv, col_xlsx, col_pq = st.columns([2, 1.5, 1.5, 1.5])
    with col_lbl:
        st.markdown(f"**{label}**")
    with col_csv:
        st.download_button(
            label="📄 Baixar CSV",
            data=csv_bytes,
            file_name=f"{filename_prefix}.csv",
            mime="text/csv",
            use_container_width=True,
            on_click="ignore",
        )
    with col_xlsx:
        st.download_button(
            label="📊 Baixar Excel",
            data=excel_bytes,
            file_name=f"{filename_prefix}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            on_click="ignore",
        )
    with col_pq:
        st.download_button(
            label="📦 Baixar Parquet",
            data=parquet_bytes,
            file_name=f"{filename_prefix}.parquet",
            mime="application/octet-stream",
            use_container_width=True,
            on_click="ignore",
        )
