"""Quando cada símbolo foi negociado de fato: primeiro e último pregão no COTAHIST da B3, de 2010 a 2026, para os símbolos que a leitura usa: candidatos com antecessores, janelas, cadastro de companhias, rótulos do painel e instrumento medido.

Executar da raiz: python data/audits/instrumento_20261031/gerar_tickers_b3.py
Os intervalos de candidatos_v16.csv são de séries emendadas, não de símbolos: ELET6 e AXIA6 dividem uma linha que começa em 2011. O último rótulo do painel também não serve, porque ele para quando o painel
muda de classe, não quando o símbolo muda: ELET6 sai dos rótulos em 2016 e foi negociada até 2025. O pregão é a única data que prova que o símbolo existia.
Direitos e bônus de subscrição (BDI 10 e 22) não contam: KLBN11 foi direito de debênture em 2013, antes de a unit existir.
Saída: tickers_b3_v17.csv (ticker, first_trade, last_trade). Um símbolo sem negócio no COTAHIST fica fora, e a leitura o trata como sem data.
"""
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
COTAHIST = "data/research/cotahist_vista_v11_20261004/anos/*.parquet"
CANDIDATES = "data/audits/formacao_v16_20261028/candidatos_v16.csv"
WINDOWS = "data/research/round19/janelas_ticker_v16.csv"
COMPANIES = "data/exports/v17_20261030/empresas_v17.parquet"
PANEL = "data/exports/v17_20261030/painel_fundamentos.parquet"
RIGHTS_BDI = ["10", "22"]


def main():
    candidates = pl.read_csv(CANDIDATES, infer_schema_length=0)
    chain = candidates["predecessor_ticker"].drop_nulls().str.split(">").explode()
    listed = pl.read_parquet(COMPANIES, columns=["ticker"])["ticker"].drop_nulls().str.split(", ").explode()
    panel = pl.read_parquet(PANEL, columns=["ticker", "provider_symbol"])
    labels = panel["ticker"].drop_nulls().str.split(", ").explode()
    measured = panel["provider_symbol"].drop_nulls().str.replace(r"[.](SA|B3)$", "")
    symbols = sorted(set(candidates["ticker"].to_list()) | set(chain.to_list()) | set(pl.read_csv(WINDOWS, infer_schema_length=0)["ticker"].to_list()) | set(listed.to_list()) | set(labels.to_list()) | set(measured.to_list()))
    traded = (pl.scan_parquet(COTAHIST).filter(pl.col("ticker").is_in(symbols) & ~pl.col("bdi_code").is_in(RIGHTS_BDI)).group_by("ticker").agg(pl.col("date").min().alias("first_trade"), pl.col("date").max().alias("last_trade"), pl.len().alias("pregoes"))
              .sort("ticker").collect().with_columns(pl.col("first_trade").str.slice(0, 10), pl.col("last_trade").str.slice(0, 10)))
    traded.write_csv(O / "tickers_b3_v17.csv")
    missing = sorted(set(symbols) - set(traded["ticker"].to_list()))
    summary = {"simbolos": len(symbols), "com_negocio": traded.height, "sem_negocio": missing, "ultimo_pregao": traded["last_trade"].max(), "primeiro_pregao": traded["first_trade"].min()}
    (O / "resumo_tickers_b3.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
