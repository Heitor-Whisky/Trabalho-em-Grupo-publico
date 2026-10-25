"""Recontagem das lacunas internas (sandwich gaps) da v14.1 e da v15, nas três camadas da auditoria que motivou o plano v15.

Executar da raiz: python data/audits/didatico_v15_20261025/recontar_lacunas_v15.py
- camada 1: lacunas internas do painel contábil PIT (gap_state internal nas lacunas finais), por causa primária;
- camada 2: lacunas internas das variáveis de mercado dentro da base (valor nulo entre o primeiro e o último valor da companhia);
- camada 3: formações intermediárias excluídas da base (entre a primeira e a última formação incluída da companhia, na grade
  companhia × data de estado_empresa_data, que conta também as datas sem demonstração), por exclusão primária. Na v14.1 a conta dá
  1.190, a do plano (991 nas linhas observadas mais 199 sem demonstração).
Saídas nesta pasta: recontagem_camada_{1,2,3}.csv (v14.1, v15 e diferença).
"""
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
RUNS = {"v14_1": ("data/exports/mestrado_didatico_v14_1_20261019", "data/audits/v14_1_20261019/pit/lacunas_final/celulas.parquet"),
        "v15": ("data/exports/mestrado_didatico_v15_20261025", "data/audits/v15_20261024/pit/lacunas_final/celulas.parquet")}
MARKET = ["mom_pct", "beta_capm", "bm", "ln_me"]


def accounting(cells):
    return pl.read_parquet(cells, columns=["gap_state", "primary_cause"]).filter(pl.col("gap_state") == "internal").group_by("primary_cause").len()


def market(base):
    b = pl.read_parquet(f"{base}/base_principal.parquet", columns=["company_id", "formation_date"] + MARKET).sort("company_id", "formation_date")
    rows = []
    for v in MARKET:
        x = b.with_columns(pl.col(v).is_not_null().alias("ok")).with_columns(
            pl.col("ok").cum_sum().over("company_id").alias("antes"), pl.col("ok").reverse().cum_sum().reverse().over("company_id").alias("depois"))
        rows.append({"variavel": v, "len": x.filter(~pl.col("ok") & (pl.col("antes") > 0) & (pl.col("depois") > 0)).height})
    return pl.DataFrame(rows)


def intermediate(base):
    o = pl.read_parquet(f"{base}/estado_empresa_data.parquet", columns=["company_id", "formation_date", "included_main", "primary_exclusion"]).with_columns(
        pl.col("included_main").cast(pl.Boolean).fill_null(False))
    span = o.filter(pl.col("included_main")).group_by("company_id").agg(pl.col("formation_date").min().alias("a"), pl.col("formation_date").max().alias("b"))
    mid = o.join(span, on="company_id").filter(~pl.col("included_main") & (pl.col("formation_date") > pl.col("a")) & (pl.col("formation_date") < pl.col("b")))
    return mid.group_by("primary_exclusion").len()


def side_by_side(frames, key):
    a, b = (f.rename({"len": t}) for t, f in frames.items())
    j = a.join(b, on=key, how="full", coalesce=True).fill_null(0)
    return j.with_columns((pl.col("v15").cast(pl.Int64) - pl.col("v14_1").cast(pl.Int64)).alias("diferenca")).sort("v15", descending=True)


def main():
    layers = {1: ("primary_cause", accounting, 1), 2: ("variavel", market, 0), 3: ("primary_exclusion", intermediate, 0)}
    for n, (key, fn, which) in layers.items():
        t = side_by_side({tag: fn(paths[which]) for tag, paths in RUNS.items()}, key)
        t.write_csv(O / f"recontagem_camada_{n}.csv")
        print(f"camada {n}: v14.1 {t['v14_1'].sum()} → v15 {t['v15'].sum()}")


if __name__ == "__main__":
    main()
