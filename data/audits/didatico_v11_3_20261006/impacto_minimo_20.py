"""Impacto do mínimo de observações por companhia na base v11.3 (cenário, não critério principal; decisão D1 mantida).

Executar da raiz: python data/audits/didatico_v11_3_20261006/impacto_minimo_20.py
Lê só data/exports/mestrado_didatico_v11_3_20261006/base_principal.parquet e conta, para os limiares 0, 8, 16 e 20 (contagem ex post
na amostra principal, como n_firm_main): linhas e companhias mantidas, na principal e na amostra comum (complete_ampliado), por
período (construção até 2019 e teste), entre as companhias novas da v11 (new_v11) e pelo ano da primeira linha. Também a
distribuição de linhas por companhia (faixas) e as companhias com uma linha só. Nada é filtrado na base.
Saídas nesta pasta: impacto_minimo_20.csv, distribuicao_linhas_por_companhia.csv e impacto_minimo_20.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v11_3_20261006/base_principal.parquet"
THRESHOLDS = [0, 8, 16, 20]


def main():
    b = pl.read_parquet(BASE, columns=["company_id", "name", "formation_date", "split", "complete_ampliado", "new_v11"]).with_columns(
        pl.col("formation_date").cast(pl.Date))
    n = b.group_by("company_id").agg(pl.len().alias("rows"), pl.col("formation_date").min().dt.year().alias("first_year"))
    b = b.join(n, on="company_id")
    out = []
    for k in THRESHOLDS:
        keep = b.filter(pl.col("rows") >= k)
        common = keep.filter(pl.col("complete_ampliado"))
        out.append({"minimo": k, "linhas": keep.height, "companhias": keep["company_id"].n_unique(),
                    "linhas_construcao": int((keep["split"] == "construction").sum()), "linhas_teste": int((keep["split"] == "test").sum()),
                    "linhas_comum": common.height, "companhias_comum": common["company_id"].n_unique(),
                    "companhias_novas_v11": keep.filter(pl.col("new_v11"))["company_id"].n_unique(), "linhas_novas_v11": int(keep["new_v11"].sum())})
    table = pl.DataFrame(out)
    table.write_csv(O / "impacto_minimo_20.csv")
    bands = (n.with_columns(pl.when(pl.col("rows") < 4).then(pl.lit("1-3")).when(pl.col("rows") < 8).then(pl.lit("4-7")).when(pl.col("rows") < 16)
                            .then(pl.lit("8-15")).when(pl.col("rows") < 20).then(pl.lit("16-19")).otherwise(pl.lit("20+")).alias("faixa"))
             .group_by("faixa").agg(pl.len().alias("companhias"), pl.col("rows").sum().alias("linhas")).sort("faixa"))
    bands.write_csv(O / "distribuicao_linhas_por_companhia.csv")
    short = n.filter(pl.col("rows") < 20)
    summary = {"base": BASE.relative_to(ROOT).as_posix(), "por_limiar": out, "faixas": bands.to_dicts(),
               "abaixo_de_20": {"companhias": short.height, "linhas": int(short["rows"].sum()),
                                "comecam_em_2020_ou_depois": int((short["first_year"] >= 2020).sum())},
               "uma_linha": b.filter(pl.col("rows") == 1).select("company_id", "name").unique().sort("company_id").to_dicts()}
    (O / "impacto_minimo_20.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(table)
    print(json.dumps({k: v for k, v in summary.items() if k != "por_limiar"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
