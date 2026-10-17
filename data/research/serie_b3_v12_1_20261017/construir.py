"""Séries diárias de retorno total da B3 de dois candidatos novos da formação v12.1 (17/10/2026), pela política de preços v1.

Executar da raiz: python data/research/serie_b3_v12_1_20261017/construir.py
Mesmas regras e limiares de data/research/serie_b3_v12_20261017/construir.py (marketdata/services/b3_total_return.py, JUMP 0,4,
JUNCTION 0,3, identidade 5/90%, BDI 02, 05, 06, 07 e 08 da política v1), aplicadas a dois tickers:
- ALLL3 (BRALLLACNOR6), da ALL América Latina Logística, hoje Rumo S.A. (BR_CVM_017450), de 2011 a 31/03/2015. É a ação própria da
  companhia antes da reorganização: de 01/04/2015 a 10/03/2017 o RUMO3 (BRRUMOACNOR3) era da Rumo Logística (CVM 23450), outra
  emissora (E13 da revisão v11), e o RAIL3 (BRRAILACNOR9) começa em 13/03/2017. Proventos: códigos ALLL e RAIL da coleta das
  277 (data/research/eventos_b3_20261002). A B3 lista os proventos da ALL de 2003 em diante sob o código atual da emissora (RAIL);
  sob ALLL só ficaram os de 2002. A identidade é conferida como nas séries das 277: o fechamento anterior à data ex informado pela
  B3 é igual ao fechamento bruto do ALLL3 na COTAHIST no mesmo dia (falha se menos de 90% com 5 ou mais registros).
- SNSL3M (BRSNSLACNOR9), da Sinqia (BR_CVM_022799), de 08/03/2013 a 31/01/2014, no Bovespa Mais; o mesmo ISIN passa a SNSL3 em
  03/02/2014 (segmento principal). Na formação esta série só serve à medida de liquidez (sucessão de liquidez SNSL3M > SQIA3): as
  janelas do SNSL3M nunca têm histórico de um ano. A coleta das 277 não tem o código SNSL; os proventos da Sinqia estão sob SQIA, e
  nenhum cai no período do SNSL3M (conferido abaixo).
Nenhum símbolo coincide com as séries da formação v12, que não são regravadas.
Saídas: cotacoes.parquet, series_b3.parquet, eventos_vinculados.parquet, quebras.csv, saltos_nao_explicados.csv, manifest.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import cash_events, stock_events, total_return
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
EVENTS_277 = ROOT / "data/research/eventos_b3_20261002"
FORMATION_SERIES = ROOT / "data/audits/formacao_v12_20261017/candidatos/series_b3_formacao_v12.parquet"
YAHOO = ROOT / "data/research/precos_yahoo_v12_20261017/precos.parquet"
CANDIDATES = [("BR_CVM_017450", "ALLL3", "ON", "BRALLLACNOR6", "2011-01-03", "2015-03-31"),
              ("BR_CVM_022799", "SNSL3M", "ON", "BRSNSLACNOR9", "2013-03-08", "2014-01-31")]
CODES = {"ALLL": "BR_CVM_017450", "RAIL": "BR_CVM_017450", "SQIA": "BR_CVM_022799", "SNSL": "BR_CVM_022799"}
JUMP = 0.4


def main():
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    allowed = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    tickers = [c[1] for c in CANDIDATES]
    scan = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("ticker").is_in(tickers) & pl.col("market_type_code").is_in(policy["markets"]))
    raw = scan.filter(pl.col("bdi_code").is_in(allowed)).collect()
    raw = raw.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
    raw.write_parquet(O / "cotacoes.parquet", compression="zstd")
    quotes = raw.select("ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
                        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw")
    parts = []
    for company, ticker, share_class, isin, first, last in CANDIDATES:
        bars = quotes.filter((pl.col("ticker") == ticker))
        if bars.height == 0 or set(bars["isin"].to_list()) != {isin}:
            raise ValueError(f"{ticker}: pregões ausentes ou com outro ISIN")
        if str(bars["date"].max()) > last:  # pregões de 2010 ficam (antes do início da cobertura dos candidatos, como nas séries das 277)
            raise ValueError(f"{ticker}: pregões depois do fim da validade {last}")
        parts.append(bars.with_columns(pl.lit(ticker + ".B3").alias("provider_symbol"), pl.lit(company).alias("company_id"),
                                       pl.lit(share_class).alias("share_type"), pl.col("ticker").alias("source_ticker")))
    bars = pl.concat(parts).sort("provider_symbol", "date")
    codes = pl.DataFrame({"code": list(CODES), "company_id": list(CODES.values())})
    cash_raw = pl.read_parquet(EVENTS_277 / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    stock_raw = pl.read_parquet(EVENTS_277 / "eventos_acoes.parquet").join(codes, on="code", how="inner")
    cash = cash_events(cash_raw.to_dicts())
    number = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
    check = (cash_raw.filter(pl.col("company_id") == "BR_CVM_017450").select(
        "code", "typeStock", pl.col("dateClosingPricePriorExDate").str.to_date("%d/%m/%Y", strict=False).alias("date"),
        number("closingPricePriorExDate").alias("b3_close")).unique()
        .join(quotes.filter(pl.col("ticker") == "ALLL3").select("date", "close_raw", pl.lit("ON").alias("typeStock")), on=["date", "typeStock"], how="inner"))
    identity = {"records_matched": check.height,
                "records_equal": int(((check["close_raw"] - check["b3_close"]).abs() <= 0.005 + 1e-6 * check["close_raw"].abs()).sum())}
    if identity["records_matched"] >= 5 and identity["records_equal"] < 0.9 * identity["records_matched"]:
        raise ValueError(f"proventos de outro emissor? {identity}")
    if stock_raw.height:
        stock = stock_events(stock_raw.to_dicts())
    else:  # nenhum evento em ações dos dois códigos: tabela vazia com o esquema do módulo
        any_row = pl.read_parquet(EVENTS_277 / "eventos_acoes.parquet").head(1).with_columns(pl.lit("_").alias("company_id"))
        stock = stock_events(any_row.to_dicts()).clear()
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=0.3)
    series = series.with_columns(pl.lit("b3_cotahist_total_return").alias("price_source"),
                                 (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                 .log().alias("log_gross"))
    # Sinqia: nenhum provento da coleta (SQIA) com data ex no período do SNSL3M.
    sinqia_in_period = cash.filter((pl.col("company_id") == "BR_CVM_022799") & pl.col("com_date").cast(pl.String).is_between(pl.lit("2013-03-08"), pl.lit("2014-01-31")))
    breaks = series.filter(pl.col("break_reason").is_not_null()).select("provider_symbol", "date", "break_reason", "events", "ex_marks", "log_gross",
                                                                       "adjustment_segment")
    unexplained = series.filter((pl.col("log_gross").abs() > JUMP) & ~pl.col("ratio_event") & pl.col("break_reason").is_null()).select(
        "provider_symbol", "date", "events", "ex_marks", "close", "log_gross")
    existing = set(pl.read_parquet(FORMATION_SERIES, columns=["provider_symbol"])["provider_symbol"].unique().to_list()) | set(
        pl.read_parquet(YAHOO, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    if set(series["provider_symbol"].unique().to_list()) & existing:
        raise ValueError("símbolo novo já existe nas séries da formação v12 ou no Yahoo")
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    bound.write_parquet(O / "eventos_vinculados.parquet")
    breaks.write_csv(O / "quebras.csv")
    unexplained.write_csv(O / "saltos_nao_explicados.csv")
    outputs = ["cotacoes.parquet", "series_b3.parquet", "eventos_vinculados.parquet", "quebras.csv", "saltos_nao_explicados.csv"]
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [VISTA / "manifest.json", POLICY_V1, EVENTS_277 / "eventos_dinheiro.parquet", EVENTS_277 / "eventos_acoes.parquet", FORMATION_SERIES, YAHOO]},
        "code": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROOT / "marketdata/services/b3_total_return.py", Path(__file__)]},
        "allowed_bdi": allowed,
        "bars_by_symbol": {r["provider_symbol"]: [r["n"], str(r["a"]), str(r["b"])] for r in series.group_by("provider_symbol").agg(
            pl.len().alias("n"), pl.col("date").min().alias("a"), pl.col("date").max().alias("b")).sort("provider_symbol").iter_rows(named=True)},
        "bdi_by_symbol": {r["ticker"]: r["bdi"] for r in raw.group_by("ticker").agg(pl.col("bdi_code").unique().sort().alias("bdi")).iter_rows(named=True)},
        "cash_events_by_company": cash.group_by("company_id").len().sort("company_id").to_dicts(),
        "bound_events": bound.group_by("provider_symbol", "kind", "label").len().sort("provider_symbol", "kind", "label").to_dicts(),
        "sinqia_cash_events_in_snsl3m_period": sinqia_in_period.height,
        "issuer_identity_alll3": identity,
        "segment_breaks": breaks.with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "jumps_unexplained": unexplained.with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "outputs_sha256": {p: compute_file_sha256(O / p) for p in outputs}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("inputs", "code", "outputs_sha256")}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
