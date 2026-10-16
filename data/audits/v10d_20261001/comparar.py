"""v10d: compara valores de uma rodada v10d com a rodada oficial anterior, por variável.

Uso (da raiz): python data/audits/v10d_20261001/comparar.py <pit|restated> <piloto|completo>
PIT compara com a v10b (completo2); reapresentado, com a v10c. Grava comparacao_<variante>_<escopo>.csv.
"""
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
BASE = {"pit": ROOT / "data/audits/v10b_20260930/completo2/reintegrado/partitions",
        "restated": ROOT / "data/audits/v10c_20261001/restated_completo/reintegrado/partitions"}
CORE = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "net_income_owners_quarter", "cfo_quarter", "revenue_ttm", "ebit_ttm",
        "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm", "revenue_ttm_yoy", "revenue_ttm_yoy_panel", "ebit_ttm_yoy_panel",
        "net_income_total_ttm_yoy_panel", "cfo_ttm_yoy_panel", "assets", "equity_total", "financial_debt_identified", "net_debt_identified"]
COLUMNS = ["company_id", "reference_date", "variable", "value"]


def load(directory, companies):
    return pl.concat([pl.read_parquet(directory / f"{c}.parquet", columns=COLUMNS).with_columns(pl.col("reference_date").cast(pl.String))
                      for c in companies if (directory / f"{c}.parquet").exists()])


def main(variant, scope):
    new_dir = OUT / f"{variant}_{scope}/reintegrado/partitions"
    companies = sorted(p.stem for p in new_dir.glob("*.parquet"))
    new, old = load(new_dir, companies), load(BASE[variant], companies)
    joined = old.join(new, on=["company_id", "reference_date", "variable"], how="full", coalesce=True, suffix="_v10d")
    diff = (pl.col("value_v10d") - pl.col("value")).abs()
    tolerance = pl.max_horizontal(pl.lit(1e-6), pl.col("value").abs() * 1e-9)
    summary = joined.group_by("variable").agg(
        (pl.col("value").is_not_null() & pl.col("value_v10d").is_not_null() & (diff <= tolerance)).sum().alias("iguais"),
        (pl.col("value").is_not_null() & pl.col("value_v10d").is_not_null() & (diff > tolerance)).sum().alias("alterados"),
        (pl.col("value").is_null() & pl.col("value_v10d").is_not_null()).sum().alias("ganhos"),
        (pl.col("value").is_not_null() & pl.col("value_v10d").is_null()).sum().alias("perdidos"),
        pl.col("value").is_not_null().sum().alias("antes"), pl.col("value_v10d").is_not_null().sum().alias("depois")).sort("variable")
    summary.write_csv(OUT / f"comparacao_{variant}_{scope}.csv")
    changed = summary.filter((pl.col("alterados") + pl.col("ganhos") + pl.col("perdidos")) > 0)
    with pl.Config(tbl_rows=300, tbl_width_chars=200):
        print(len(companies), "companhias")
        print(changed)
        core = summary.filter(pl.col("variable").is_in(CORE) & ((pl.col("alterados") + pl.col("ganhos") + pl.col("perdidos")) > 0))
        print("VARIÁVEIS OBRIGATÓRIAS/PRINCIPAIS ALTERADAS:", core.height)
        print(core)


if __name__ == "__main__":
    main(*sys.argv[1:3])
