"""Efeito da liquidez pela COTAHIST (tema E14, inputs.liquidity_volumes) na formação v11: a formação v11 sem correções contra a mesma
formação com a liquidez pelo volume do Yahoo (formacao_v11_liquidez_yahoo.json). Executar da raiz:
    python data/audits/formacao_v11_20261004/efeito_liquidez_cotahist/comparar.py
Por (company_id, formation_date): papel escolhido, liquidez (liquidity_95) e status do retorno nas duas. Saídas: diferencas.csv e
resumo.json (contagens de troca de papel, ganho e perda de liquidez e de retorno observado, por companhia e por ano).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
F = ROOT / "data/audits/formacao_v11_20261004"
KEY = ["company_id", "formation_date"]
COLS = ["ticker", "share_class", "selection_status", "liquidity_95", "presence", "return_status_3m"]


def main():
    b3 = pl.read_parquet(F / "resultado_sem_correcoes/painel_formacao.parquet", columns=KEY + COLS)
    yh = pl.read_parquet(F / "resultado_liquidez_yahoo_sem_correcoes/painel_formacao.parquet", columns=KEY + COLS)
    j = yh.join(b3, on=KEY, suffix="_b3", validate="1:1")
    d = j.filter(pl.any_horizontal([pl.col(c).ne_missing(pl.col(c + "_b3")) for c in ["ticker", "liquidity_95", "return_status_3m"]]))
    d = d.with_columns(
        (pl.col("ticker").ne_missing(pl.col("ticker_b3")) & pl.col("ticker").is_not_null() & pl.col("ticker_b3").is_not_null()).alias("troca_de_papel"),
        (~pl.col("liquidity_95").fill_null(False) & pl.col("liquidity_95_b3").fill_null(False)).alias("ganha_liquidez"),
        (pl.col("liquidity_95").fill_null(False) & ~pl.col("liquidity_95_b3").fill_null(False)).alias("perde_liquidez"),
        ((pl.col("return_status_3m") != "observed").fill_null(True) & (pl.col("return_status_3m_b3") == "observed").fill_null(False)).alias("ganha_retorno"),
        ((pl.col("return_status_3m") == "observed").fill_null(False) & (pl.col("return_status_3m_b3") != "observed").fill_null(True)).alias("perde_retorno"))
    d.sort(KEY).write_csv(O / "diferencas.csv")
    flags = ["troca_de_papel", "ganha_liquidez", "perde_liquidez", "ganha_retorno", "perde_retorno"]
    summary = {"linhas_formacao": j.height, "linhas_com_diferenca": d.height, **{f: int(d[f].sum()) for f in flags},
               "companhias_com_troca": sorted(d.filter("troca_de_papel")["company_id"].unique().to_list()),
               "por_ano": d.group_by(pl.col("formation_date").dt.year().alias("ano")).agg(*[pl.col(f).sum() for f in flags]).sort("ano").to_dicts(),
               "trocas": d.filter("troca_de_papel").select(KEY + ["ticker", "ticker_b3"]).with_columns(pl.col("formation_date").cast(pl.String)).to_dicts()}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("por_ano", "trocas")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
