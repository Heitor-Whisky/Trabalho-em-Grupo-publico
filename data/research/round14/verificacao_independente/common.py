"""Shared loaders for the independent verification (read-only on project files)."""
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
R14 = ROOT / "data/research/round14"


def cid(code):
    return "BR_CVM_" + str(int(code)).zfill(6)


def full_sheet():
    t = pd.read_excel(ROOT / "Base_Referencia_B3_CVM_2011_2025_revisada.xlsx", sheet_name="Tickers", dtype={"isin": str, "ticker": str})
    t["cid"] = t["codigo_cvm"].map(cid)
    t["isin"] = t["isin"].where(~t["isin"].isin(["nan", "None", ""]), None)
    return pl.from_pandas(t[["cid", "nome_empresarial", "ticker", "isin", "classe_b3", "primeiro_pregao", "ultimo_pregao"]]).with_columns(
        pl.col("primeiro_pregao").cast(pl.Date), pl.col("ultimo_pregao").cast(pl.Date))


def cache(years=range(2010, 2027)):
    parts = [pl.scan_parquet(R14 / f"cotahist/anos/COTAHIST_{y}.parquet") for y in years]
    return (pl.concat(parts, how="diagonal_relaxed")
            .filter(pl.col("market_type_code").cast(pl.String).str.zfill(3) == "010")
            .select("ticker", "isin", pl.col("date").str.slice(0, 10).str.to_date().alias("date"),
                    pl.col("bdi_code").cast(pl.String).alias("bdi"), pl.col("close_per_unit").alias("close"), "volume", "trades_count")
            .collect())


def selection():
    return pl.read_parquet(ROOT / "data/research/round5/selection.parquet")
