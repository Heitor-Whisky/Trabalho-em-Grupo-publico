"""v9 x v10a em todas as variáveis e companhias: perdidos, alterados, recuperados.

Executar da raiz: python data/audits/v10a_20260929/comparar_completo.py
Diferenças monetárias acima de 4 unidades da escala-fonte (R$ 4 mil em MIL)
são listadas para revisão; razões são avaliadas pela variação relativa.
"""
import glob
import json
from pathlib import Path

import polars as pl

R = Path(__file__).resolve().parent
V9 = Path("data/exports/ttm_integrado_20260926/run/partitions")
V10 = R / "completo/reintegrado/partitions"
KEY = ["company_id", "reference_date", "variable"]
COLS = KEY + ["value_decimal", "unit", "calculation_route", "hypotheses_json"]


def light(path):
    scan = pl.scan_parquet(path)
    return scan.select([c for c in COLS if c in scan.collect_schema()]).collect()


def main():
    frames = []
    for path in sorted(glob.glob(str(V9 / "*.parquet"))):
        old, new = light(path), light(V10 / Path(path).name)
        j = old.join(new, on=KEY, how="full", coalesce=True, suffix="_v10a")
        frames.append(j.with_columns(
            pl.col("value_decimal").cast(pl.Float64).alias("v9"), pl.col("value_decimal_v10a").cast(pl.Float64).alias("v10a")).select(
            KEY + ["v9", "v10a", "value_decimal", "value_decimal_v10a", "unit", "calculation_route", "calculation_route_v10a",
                   "hypotheses_json_v10a"]))
    all_cells = pl.concat(frames, how="diagonal_relaxed")
    shared = all_cells.filter(pl.col("value_decimal").is_not_null() | pl.col("value_decimal_v10a").is_not_null())
    lost = shared.filter(pl.col("value_decimal").is_not_null() & pl.col("value_decimal_v10a").is_null())
    gained = shared.filter(pl.col("value_decimal").is_null() & pl.col("value_decimal_v10a").is_not_null())
    changed = shared.filter(pl.col("value_decimal").is_not_null() & pl.col("value_decimal_v10a").is_not_null()
                            & (pl.col("value_decimal") != pl.col("value_decimal_v10a"))).with_columns(
        (pl.col("v10a") - pl.col("v9")).abs().alias("abs_diff"),
        ((pl.col("v10a") - pl.col("v9")).abs() / pl.col("v9").abs().clip(lower_bound=1e-12)).alias("rel_diff"))
    money = pl.col("unit") == "BRL"
    review = changed.filter((money & (pl.col("abs_diff") > 4000)) | (~money & (pl.col("rel_diff") > 1e-3)))
    for name, frame in [("perdidos", lost), ("alterados", changed), ("alterados_revisar", review)]:
        frame.write_parquet(R / "completo" / f"comparacao_v9_{name}.parquet")
    new_variables = set(all_cells.filter(pl.col("value_decimal").is_null() & pl.col("v9").is_null())["variable"]) - set(
        all_cells.filter(pl.col("value_decimal").is_not_null())["variable"])
    summary = {
        "celulas_comparadas": all_cells.height, "variaveis": all_cells["variable"].n_unique(),
        "perdidos": lost.height, "perdidos_por_variavel": dict(lost.group_by("variable").len().iter_rows()),
        "recuperados": gained.filter(~pl.col("variable").is_in(sorted(new_variables))).height,
        "valores_variaveis_novas": gained.filter(pl.col("variable").is_in(sorted(new_variables))).height,
        "alterados": changed.height,
        "alterados_monetarios_max_abs": changed.filter(money)["abs_diff"].max(),
        "alterados_max_rel": changed["rel_diff"].max(),
        "alterados_acima_da_tolerancia": review.height,
        "alterados_acima_por_variavel": dict(review.group_by("variable").len().iter_rows()),
    }
    (R / "completo" / "comparacao_v9_resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
