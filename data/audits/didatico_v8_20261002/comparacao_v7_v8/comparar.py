"""Base v8 x v7: linhas mantidas, linhas novas da série B3, a data de 30/06/2026 com o ITR 2026 e o CDI.

Executar da raiz: python data/audits/didatico_v8_20261002/comparacao_v7_v8/comparar.py
Saídas: resumo.json, linhas_b3_por_ano.csv, companhias_recuperadas.csv.
As colunas winsorizadas dependem do corte transversal de cada data (que ganha linhas B3) e não são comparadas célula a célula.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
B3 = "b3_cotahist_total_return"


def main():
    a = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v7_20261002/base_principal.parquet")
    b = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v8_20261002/base_principal.parquet")
    last = pl.col("formation_date").cast(pl.Date) == pl.date(2026, 6, 30)
    both = a.select("estimation_id").join(b.select("estimation_id"), on="estimation_id")
    only_a, only_b = a.join(b, on="estimation_id", how="anti"), b.join(a, on="estimation_id", how="anti")
    skip = {c for c in a.columns if "_winsor" in c}
    cols = [c for c in a.columns if c in b.columns and c not in skip]
    kept_a = a.join(both, on="estimation_id").filter(~last).select(cols).sort("estimation_id")
    kept_b = b.join(both, on="estimation_id").filter(~last).select(cols).sort("estimation_id")
    differing = [c for c in cols if not kept_a[c].equals(kept_b[c])] if kept_a.height == kept_b.height else ["<linhas diferentes>"]
    b3 = b.filter(pl.col("price_source") == B3)
    by_year = b.group_by(pl.col("formation_date").cast(pl.Date).dt.year().alias("ano")).agg(
        pl.len().alias("linhas_v8"), (pl.col("price_source") == B3).sum().alias("linhas_b3")).sort("ano").join(
        a.group_by(pl.col("formation_date").cast(pl.Date).dt.year().alias("ano")).agg(pl.len().alias("linhas_v7")), on="ano", how="left")
    by_year.write_csv(O / "linhas_b3_por_ano.csv")
    companies = (b3.group_by("company_id", "name").agg(pl.len().alias("linhas_b3"), pl.col("ticker").unique().sort().str.join(",").alias("tickers"),
                                                        pl.col("formation_date").min().alias("primeira"), pl.col("formation_date").max().alias("ultima"))
                 .join(a.select("company_id").unique().with_columns(pl.lit(True).alias("ja_na_v7")), on="company_id", how="left")
                 .with_columns(pl.col("ja_na_v7").fill_null(False)).sort("linhas_b3", descending=True))
    companies.write_csv(O / "companhias_recuperadas.csv")
    stats = lambda f, c: {"n": f[c].drop_nulls().len(), "media": f[c].mean(), "mediana": f[c].median(), "dp": f[c].std()}
    new_a, new_b = a.filter(last), b.filter(last)
    summary = {
        "v7": {"linhas": a.height, "companhias": a["company_id"].n_unique()},
        "v8": {"linhas": b.height, "companhias": b["company_id"].n_unique(), "linhas_b3": b3.height, "companhias_com_linhas_b3": b3["company_id"].n_unique(),
               "companhias_so_com_b3": companies.filter(~pl.col("ja_na_v7")).height},
        "linhas_em_ambas": both.height, "so_v7": only_a.height, "so_v8": only_b.height,
        "so_v7_por_data": only_a.group_by("formation_date").len().sort("formation_date").to_dicts(),
        "so_v8_por_fonte": only_b.group_by("price_source").len().sort("price_source").to_dicts(),
        "mantidas_ate_2026_03_31_colunas_diferentes": differing,
        "data_2026_06_30": {"v7_linhas": new_a.height, "v8_linhas": new_b.height,
                            "v7_referencias": new_a.group_by("reference_date").len().sort("len", descending=True).head(3).to_dicts(),
                            "v8_referencias": new_b.group_by("reference_date").len().sort("len", descending=True).head(3).to_dicts(),
                            "v7_idade_mediana_dias": new_a["statement_age_days"].median(), "v8_idade_mediana_dias": new_b["statement_age_days"].median()},
        "retorno_pct": {"yahoo": stats(b.filter(pl.col("price_source") != B3), "return_future_pct"), "b3": stats(b3, "return_future_pct")},
        "cdi_pct_na_janela": stats(b, "risk_free_pct"), "excesso_cdi_pct": stats(b, "excess_rf_pct"),
        "cdi_ausente": int(b["risk_free_pct"].is_null().sum()),
        "amostra_comum_ampliado": {"v7": int(a["complete_ampliado"].sum()), "v8": int(b["complete_ampliado"].sum()),
                                   "v8_b3": int(b3["complete_ampliado"].sum())},
    }
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
