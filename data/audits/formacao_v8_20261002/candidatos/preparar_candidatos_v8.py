"""Candidatos v8: os mesmos da v6, com a série de retorno total da B3 para os papéis sem série no Yahoo.

Executar da raiz: python data/audits/formacao_v8_20261002/candidatos/preparar_candidatos_v8.py
Um candidato cujo símbolo do Yahoo não tem barras na coleta v6 (data/research/precos_yahoo_20261002/v6)
passa a usar o símbolo <ticker>.B3 de data/research/serie_b3_20261002/series_b3.parquet (mesmo
instrument_id, mesmas datas de validade); os demais continuam no Yahoo. A coluna price_source registra a fonte.
Saídas: candidatos.csv, series_b3_sem_yahoo.parquet (só os símbolos usados), resumo.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CANDIDATES = ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos.csv"
YAHOO = ROOT / "data/research/precos_yahoo_20261002/v6/precos.parquet"
SERIES = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"


def main():
    candidates = pl.read_csv(CANDIDATES, infer_schema_length=0)
    yahoo = set(pl.read_parquet(YAHOO, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    series = pl.read_parquet(SERIES)
    b3 = set(series["provider_symbol"].unique().to_list())
    b3_symbol = pl.col("ticker") + ".B3"
    use_b3 = ~pl.col("provider_symbol").is_in(sorted(yahoo)) & b3_symbol.is_in(sorted(b3))
    out = candidates.with_columns(
        pl.when(use_b3).then(pl.lit("b3_cotahist_total_return")).when(pl.col("provider_symbol").is_in(sorted(yahoo)))
        .then(pl.lit("yahoo_chart_adjusted_close")).alias("price_source"),
        pl.when(use_b3).then(b3_symbol).otherwise(pl.col("provider_symbol")).alias("provider_symbol"))
    out = out.select(candidates.columns + ["price_source"])
    out.write_csv(O / "candidatos.csv")
    used = sorted(out.filter(pl.col("price_source") == "b3_cotahist_total_return")["provider_symbol"].unique().to_list())
    subset = series.filter(pl.col("provider_symbol").is_in(used)).select(
        "provider_symbol", "date", "source_ticker", "isin", "close", "adjusted_close", "volume", "financial_volume", "trades",
        "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "price_source")
    subset.write_parquet(O / "series_b3_sem_yahoo.parquet", compression="zstd")
    without = out.filter(pl.col("price_source").is_null())
    summary = {"candidates": out.height, "by_price_source": out.group_by("price_source").len().sort("price_source").to_dicts(),
               "b3_symbols": len(used), "b3_companies": out.filter(pl.col("price_source") == "b3_cotahist_total_return")["company_id"].n_unique(),
               "b3_bars": subset.height, "b3_segment_breaks": int(subset["break_reason"].is_not_null().sum()),
               "b3_breaks_by_reason": subset.filter(pl.col("break_reason").is_not_null()).group_by("break_reason").len().sort("break_reason").to_dicts(),
               "without_any_series": without.select("company_id", "ticker").to_dicts(),
               "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [CANDIDATES, YAHOO, SERIES]}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in summary.items() if k != "inputs"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
