"""Compara partições de duas releases: perdidos, alterados, recuperados (por variável e ano).

Uso (da raiz): python data/audits/v10b_20260930/comparar.py ANTERIOR NOVA SAIDA.json
Diferenças monetárias acima de R$ 4 mil ou relativas acima de 0,1% vão para revisão.
"""
import glob
import json
import sys
from pathlib import Path

import polars as pl

KEY = ["company_id", "reference_date", "variable"]
CORE = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "cfo_quarter",
        "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "cfo_ttm", "revenue_ttm_yoy_panel", "revenue_ttm_yoy"]


def light(path):
    scan = pl.scan_parquet(path)
    return scan.select([c for c in KEY + ["value_decimal", "unit"] if c in scan.collect_schema()]).collect()


def main(old_dir, new_dir, output):
    frames = []
    for path in sorted(glob.glob(str(Path(new_dir) / "*.parquet"))):
        old_path = Path(old_dir) / Path(path).name
        new = light(path)
        old = light(old_path) if old_path.exists() else new.clear()
        frames.append(old.join(new, on=KEY, how="full", coalesce=True, suffix="_new"))
    cells = pl.concat(frames, how="diagonal_relaxed").with_columns(
        pl.col("value_decimal").cast(pl.Float64).alias("a"), pl.col("value_decimal_new").cast(pl.Float64).alias("b"),
        pl.col("reference_date").str.slice(0, 4).alias("year"))
    lost = cells.filter(pl.col("a").is_not_null() & pl.col("b").is_null())
    gained = cells.filter(pl.col("a").is_null() & pl.col("b").is_not_null())
    changed = cells.filter(pl.col("a").is_not_null() & pl.col("b").is_not_null() & (pl.col("value_decimal") != pl.col("value_decimal_new"))).with_columns(
        (pl.col("b") - pl.col("a")).abs().alias("abs_diff"), ((pl.col("b") - pl.col("a")).abs() / pl.col("a").abs().clip(lower_bound=1e-12)).alias("rel_diff"))
    review = changed.filter(((pl.col("unit") == "BRL") & (pl.col("abs_diff") > 4000)) | ((pl.col("unit") != "BRL") & (pl.col("rel_diff") > 1e-3)))
    out = Path(output)
    for name, frame in [("perdidos", lost), ("recuperados", gained), ("alterados", changed), ("alterados_revisar", review)]:
        frame.write_parquet(out.with_name(out.stem + "_" + name + ".parquet"))
    core_gain = gained.filter(pl.col("variable").is_in(CORE)).group_by("variable", "year").len().sort("variable", "year")
    summary = {"cells": cells.height, "lost": lost.height, "lost_by_variable": dict(lost.group_by("variable").len().iter_rows()),
               "gained": gained.height, "changed": changed.height, "changed_review": review.height,
               "changed_review_by_variable": dict(review.group_by("variable").len().iter_rows()),
               "core_gain_by_variable": dict(gained.filter(pl.col("variable").is_in(CORE)).group_by("variable").len().iter_rows()),
               "core_gain_by_year": {f"{v}|{y}": n for v, y, n in core_gain.iter_rows()}}
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "core_gain_by_year"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
