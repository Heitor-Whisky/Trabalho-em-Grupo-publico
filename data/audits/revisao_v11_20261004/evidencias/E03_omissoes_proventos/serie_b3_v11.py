"""E03: série de retorno total da B3 reconstruída para a varredura de omissões de proventos (revisão v11).

Executar da raiz: python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/serie_b3_v11.py
(é chamado também por varrer_omissoes.py). Só lê insumos do projeto e grava em tmp/ desta pasta.

Mesma regra das séries oficiais (data/research/serie_b3_20261002/construir.py e serie_b3_recuperadas_20261003),
com três diferenças de insumo, todas para cobrir os tickers históricos e renomeados:
- pregões: COTAHIST do mercado à vista com todos os papéis (data/research/cotahist_vista_v11_20261004), em vez das
  extrações por lista de tickers; política de BDI de cada grupo (02 e 05 a 08 para as 277; mais o 58 para as
  recuperadas da round14), como nas extrações v8 e das recuperadas;
- linhagens: os candidatos da própria formação v9 (formacao_v9_20261003/candidatos/candidatos.csv), com os
  antecessores (predecessor_ticker, cadeia A>B); os pregões do ticker antigo valem até o primeiro pregão do novo;
- proventos: as duas coletas da B3 (eventos_b3_20261002 e eventos_b3_recuperadas_20261003) juntas, ligadas à
  companhia por todos os códigos de 4 letras dos seus tickers e antecessores; eventos em ações pelo ISIN dos pregões.
Regras de b3_total_return.total_return com marker_breaks=True e junction_break_log=0,3 (como nas oficiais).
"""
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import cash_events, stock_events, total_return

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
TMP = O / "tmp"
CANDIDATES = ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos.csv"
VISTA = sorted((ROOT / "data/research/cotahist_vista_v11_20261004/anos").glob("COTAHIST_VISTA_*.parquet"))
EVENTS = [ROOT / "data/research/eventos_b3_20261002", ROOT / "data/research/eventos_b3_recuperadas_20261003"]
SELECTION = ROOT / "data/research/round14/selecao_335.parquet"
RECOVERED = "recovered_round14_boundary_review"
BDI_277, BDI_RECOVERED = ["02", "05", "06", "07", "08"], ["02", "05", "06", "07", "08", "58"]
JUNCTION = 0.3


def recovered_ids():
    sel = pl.read_parquet(SELECTION)
    return sorted(sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list())


def candidates():
    return pl.read_csv(CANDIDATES, infer_schema_length=0)


def codes(cand):
    """Company of each four-letter code (tickers and predecessors), as in construir.py."""
    return pl.concat([cand.select("company_id", pl.col("ticker").alias("t")),
                      cand.filter(pl.col("predecessor_ticker").is_not_null())
                      .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                     ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique()


def quotes(tickers):
    q = pl.scan_parquet(VISTA).filter(pl.col("ticker").is_in(tickers)).select(
        "ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw",
        "quote_factor", "bdi_code", "source_file", "source_line", "source_sha256").collect()
    return q


def series_bars(cand, q, recovered):
    rows = cand.select("company_id", "ticker", "share_class", "predecessor_ticker").unique().sort("company_id", "ticker")
    if rows["ticker"].is_duplicated().any():
        raise ValueError("ticker em mais de uma linhagem de candidatos")
    parts = []
    for r in rows.iter_rows(named=True):
        allowed = BDI_RECOVERED if r["company_id"] in recovered else BDI_277
        chain = (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else []) + [r["ticker"]]
        later = None
        for source in reversed(chain):
            bars = q.filter((pl.col("ticker") == source) & pl.col("bdi_code").is_in(allowed))
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                later = bars["date"].min()
                parts.append(bars.with_columns(pl.lit(r["ticker"] + ".B3").alias("provider_symbol"), pl.lit(r["company_id"]).alias("company_id"),
                                               pl.lit(r["share_class"]).alias("share_type"), pl.col("ticker").alias("source_ticker")))
    bars = pl.concat(parts).sort("provider_symbol", "date")
    if bars.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("pregão repetido na série reconstruída")
    return bars


def raw_events(code_map):
    cash = pl.concat([pl.read_parquet(e / "eventos_dinheiro.parquet").with_columns(pl.lit(e.name).alias("coleta")) for e in EVENTS])
    stock = pl.concat([pl.read_parquet(e / "eventos_acoes.parquet").with_columns(pl.lit(e.name).alias("coleta")) for e in EVENTS],
                      how="diagonal_relaxed")
    cash = cash.join(code_map, on="code", how="inner")
    stock = stock.join(code_map, on="code", how="inner")
    return cash, stock


def build():
    cand = candidates()
    recovered = recovered_ids()
    tickers = sorted(set(cand["ticker"].to_list()) | {t for p in cand["predecessor_ticker"].drop_nulls().to_list() for t in p.split(">")})
    q = quotes(tickers)
    bars = series_bars(cand, q, recovered)
    code_map = codes(cand)
    cash_raw, stock_raw = raw_events(code_map)
    cash = cash_events(cash_raw.drop("coleta", "code").unique().to_dicts())
    stock = stock_events(stock_raw.drop("coleta", "code", "remarks").unique().to_dicts())
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=JUNCTION)
    series = series.with_columns(pl.lit("b3_cotahist_total_return").alias("price_source"),
                                 (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                 .log().alias("log_gross"))
    return series, bound, cash_raw, stock_raw, cash


def main():
    TMP.mkdir(exist_ok=True)
    series, bound, cash_raw, stock_raw, cash = build()
    series.write_parquet(TMP / "serie_b3_v11.parquet", compression="zstd")
    bound.write_parquet(TMP / "eventos_vinculados_v11.parquet")
    cash_raw.write_parquet(TMP / "proventos_brutos_ligados.parquet")
    print(series.height, series["provider_symbol"].n_unique(), bound.height)


if __name__ == "__main__":
    main()
