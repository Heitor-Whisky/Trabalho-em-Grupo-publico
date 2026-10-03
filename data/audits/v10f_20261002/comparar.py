"""v10f: compara uma rodada v10f (com ITR 2026) com a rodada v10d correspondente, por variável e período.

Uso (da raiz): python data/audits/v10f_20261002/comparar.py <pit|restated|icpc09> <piloto|completo>
Referências até 2025 devem ficar iguais na PIT (o ITR 2026 não muda o que era conhecido antes); na
reapresentada, podem mudar quando o ITR 2026 reapresenta trimestres de 2025 (colunas comparativas).
Grava comparacao_<variante>_<escopo>.csv (todas as referências até 2025) e as linhas de 2026 por variável.
"""
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
BASE = {"pit": ROOT / "data/audits/v10d_20261001/pit_completo/reintegrado/partitions",
        "restated": ROOT / "data/audits/v10d_20261001/restated_completo/reintegrado/partitions",
        "icpc09": ROOT / "data/audits/v10c_20261001/icpc09_completo/reintegrado/partitions"}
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
    before = new.filter(pl.col("reference_date") < "2026-01-01")
    joined = old.join(before, on=["company_id", "reference_date", "variable"], how="full", coalesce=True, suffix="_v10f")
    diff = (pl.col("value_v10f") - pl.col("value")).abs()
    tolerance = pl.max_horizontal(pl.lit(1e-6), pl.col("value").abs() * 1e-9)
    summary = joined.group_by("variable").agg(
        (pl.col("value").is_not_null() & pl.col("value_v10f").is_not_null() & (diff <= tolerance)).sum().alias("iguais"),
        (pl.col("value").is_not_null() & pl.col("value_v10f").is_not_null() & (diff > tolerance)).sum().alias("alterados"),
        (pl.col("value").is_null() & pl.col("value_v10f").is_not_null()).sum().alias("ganhos"),
        (pl.col("value").is_not_null() & pl.col("value_v10f").is_null()).sum().alias("perdidos"),
        pl.col("value").is_not_null().sum().alias("antes"), pl.col("value_v10f").is_not_null().sum().alias("depois")).sort("variable")
    added = new.filter(pl.col("reference_date") >= "2026-01-01").group_by("variable").agg(
        pl.col("value").is_not_null().sum().alias("valores_2026"), pl.col("company_id").n_unique().alias("companhias_2026"))
    summary = summary.join(added, on="variable", how="full", coalesce=True).sort("variable")
    summary.write_csv(OUT / f"comparacao_{variant}_{scope}.csv")
    changed = summary.filter((pl.col("alterados") + pl.col("ganhos") + pl.col("perdidos")).fill_null(0) > 0)
    by_reference = (joined.filter(pl.col("value").is_not_null() & pl.col("value_v10f").is_not_null() & (diff > tolerance))
                    .group_by("reference_date").len().sort("reference_date"))
    with pl.Config(tbl_rows=300, tbl_width_chars=200):
        print(len(companies), "companhias; referências 2026:", sorted(new.filter(pl.col("reference_date") >= "2026-01-01")["reference_date"].unique().to_list()))
        print("ATÉ 2025 — variáveis com diferença:", changed.height)
        print(changed)
        print("diferenças por referência:", by_reference)
        core = summary.filter(pl.col("variable").is_in(CORE))
        print("PRINCIPAIS (2026 incluído):")
        print(core)


if __name__ == "__main__":
    main(*sys.argv[1:3])
