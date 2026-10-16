"""Séries B3 encadeadas da GOL (GOLL4 > GOLL54) e da Azul (AZUL4 > AZUL54 > AZUL53 > AZUL3) para a formação v11.

Executar da raiz: python data/research/serie_b3_sucessoes_v11_20261004/construir.py
As duas companhias são das 58 recuperadas na round14 (política de preços v2: BDI 58 aceito com alerta) e na v9 usam as séries
GOLL4.B3 e AZUL4.B3 (data/research/serie_b3_recuperadas_20261003), que terminam na troca de código. A lista de sucessões
verificada no tema E09 (data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/sucessoes.csv) liga os códigos;
aqui só se monta a série, com as regras e os limiares das recuperadas (marketdata/services/b3_total_return.py, JUNCTION 0,3):
- pregões: os da extração das recuperadas para GOLL4 e AZUL4 (os mesmos da v9) e, para GOLL54, AZUL54, AZUL53 e AZUL3, os da
  COTAHIST à vista da v11 (data/research/cotahist_vista_v11_20261004) com o filtro da extração v2 (mercado 010, BDI 02, 05, 06,
  07, 08 e 58, bdi_alert = BDI 58, uma linha por código e pregão: a primeira do arquivo), até o corte de 01/10/2026;
- eventos: os da coleta das recuperadas (data/research/eventos_b3_recuperadas_20261003; códigos GOLL e AZUL, com os dois
  grupamentos do AZUL53 de 2026).
As junções com |ln| > 0,3 (GOLL4 > GOLL54, AZUL4 > AZUL54 e AZUL54 > AZUL53) quebram a série. As janelas que as atravessam ficam
sem retorno, e a formação as suspende pelas decisões do E09. A conversão de 75 ON por PN de 13/01/2026 não entra no preço:
a junção quebra de qualquer forma, e nenhuma janela incluída a atravessa.
Conferências (falham): pregões e preço ajustado da série nova idênticos aos da série da v9 até o último pregão do código antigo;
cada junção na data da lista de sucessões; nenhum símbolo novo nas séries já usadas.
Saídas: series_b3.parquet (GOLL54.B3 e AZUL3.B3), quebras.csv, juncoes_linhagem.csv, manifest.json.
"""
import csv
import json
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import cash_events, stock_events, total_return
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
RECOVERED_QUOTES = ROOT / "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"
POLICY_V2 = ROOT / "data/research/cotahist_b3_recuperadas_20261003/politica_precos_v2.json"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
EVENTS = ROOT / "data/research/eventos_b3_recuperadas_20261003"
V9_SERIES = ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"
USED_SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", V9_SERIES, ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"]
SUCCESSIONS = ROOT / "data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/sucessoes.csv"
CUTOFF = "2026-10-01"
JUNCTION = 0.3
CHAINS = {"GOLL54": dict(company_id="BR_CVM_019569", share_class="PN", chain=["GOLL4", "GOLL54"], old="GOLL4.B3"),
          "AZUL3": dict(company_id="BR_CVM_024112", share_class="ON", chain=["AZUL4", "AZUL54", "AZUL53", "AZUL3"], old="AZUL4.B3")}
COLUMNS = ["ticker", "date", "close", "volume", "financial_volume", "trades", "isin", "share_spec", "dist_number", "close_raw", "bdi_code", "bdi_alert"]


def quotes():
    """Old codes from the recovered extraction (as in v9); new codes from the v11 COTAHIST à vista with the v2 filter."""
    policy = json.loads(POLICY_V2.read_text("utf8"))
    allowed = sorted(k for k, v in policy["bdi"].items() if v.get("decision") in ("allow", "allow_with_alert"))
    alert = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow_with_alert")
    assert allowed == ["02", "05", "06", "07", "08", "58"] and alert == ["58"], (allowed, alert)
    old = {c["chain"][0] for c in CHAINS.values()}
    new = sorted({t for c in CHAINS.values() for t in c["chain"]} - old)
    rec = pl.read_parquet(RECOVERED_QUOTES).filter(pl.col("ticker").is_in(sorted(old)))
    vista = (pl.scan_parquet(VISTA / "anos" / "*.parquet")
             .filter(pl.col("ticker").is_in(new) & pl.col("market_type_code").is_in(policy["markets"]) & pl.col("bdi_code").cast(pl.String).is_in(allowed)
                     & (pl.col("date") <= CUTOFF)).collect())
    duplicated = vista.group_by("ticker", "date").len().filter(pl.col("len") > 1).height
    vista = (vista.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
             .with_columns(pl.col("bdi_code").cast(pl.String).is_in(alert).alias("bdi_alert")))
    pick = lambda q: q.select("ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
                              pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number",
                              "close_raw", pl.col("bdi_code").cast(pl.String), "bdi_alert")
    both = pl.concat([pick(rec), pick(vista)])
    found = set(both["ticker"].unique().to_list())
    if found != old | set(new):
        raise ValueError(f"códigos sem pregão: {sorted(old | set(new) - found)}")
    info = {"old_codes_from": str(RECOVERED_QUOTES.relative_to(ROOT)), "new_codes_from": str(VISTA.relative_to(ROOT)), "allowed_bdi": allowed,
            "new_code_days_with_more_than_one_record": duplicated,
            "rows_by_ticker_bdi": both.group_by("ticker", "bdi_code").agg(pl.len().alias("rows"), pl.col("date").min().alias("first"),
                                                                          pl.col("date").max().alias("last")).sort("ticker", "bdi_code").to_dicts()}
    return both, info


def series_bars(q):
    """One series per succession: each code's bars before the first bar of the next code (as series_bars of the recovered)."""
    parts = []
    for ticker, c in CHAINS.items():
        later = None
        for source in reversed(c["chain"]):
            bars = q.filter(pl.col("ticker") == source)
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                later = bars["date"].min()
                parts.append(bars.with_columns(pl.lit(ticker + ".B3").alias("provider_symbol"), pl.lit(c["company_id"]).alias("company_id"),
                                               pl.lit(c["share_class"]).alias("share_type"), pl.col("ticker").alias("source_ticker")))
    return pl.concat(parts).sort("provider_symbol", "date")


def main():
    q, quote_info = quotes()
    bars = series_bars(q)
    codes = pl.DataFrame({"company_id": [c["company_id"] for c in CHAINS.values()], "code": [t[:4] for t in CHAINS]})
    cash_raw = pl.read_parquet(EVENTS / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    stock_raw = pl.read_parquet(EVENTS / "eventos_acoes.parquet").join(codes, on="code", how="inner")
    cash, stock = cash_events(cash_raw.to_dicts()), stock_events(stock_raw.to_dicts())
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=JUNCTION)
    series = series.with_columns(pl.lit("b3_cotahist_total_return").alias("price_source"),
                                 (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                 .log().alias("log_gross"))
    used = set(pl.concat([pl.read_parquet(p, columns=["provider_symbol"]) for p in USED_SERIES])["provider_symbol"].unique().to_list())
    if set(series["provider_symbol"].unique().to_list()) & used:
        raise ValueError("símbolo novo já existe nas séries usadas")
    # Identity with the v9 series up to the last bar of the old code.
    v9 = pl.read_parquet(V9_SERIES)
    checks = {}
    for ticker, c in CHAINS.items():
        old = v9.filter(pl.col("provider_symbol") == c["old"]).sort("date")
        new = series.filter((pl.col("provider_symbol") == ticker + ".B3") & (pl.col("date") <= old["date"].max())).sort("date")
        same_dates = old["date"].to_list() == new["date"].to_list()
        cols = ["close", "volume", "isin", "dist_number", "adjusted_close", "adjustment_segment", "break_reason", "bdi_alert", "cash_per_share", "share_ratio"]
        equal = same_dates and all(old[k].equals(new[k], check_names=False, null_equal=True) for k in cols)
        checks[ticker] = {"old_symbol": c["old"], "bars_compared": old.height, "last_old_bar": str(old["date"].max()), "identical": bool(equal)}
        if not equal:
            diff = [k for k in cols if same_dates and not old[k].equals(new[k], check_names=False, null_equal=True)]
            raise ValueError(f"{ticker}: série nova difere da v9 até {old['date'].max()} (datas iguais: {same_dates}; colunas: {diff})")
    junctions = series.filter((pl.col("source_ticker") != pl.col("source_ticker").shift(1).over("provider_symbol")).fill_null(False)).select(
        "provider_symbol", "date", "source_ticker", "close", "log_gross", "break_reason", "events")
    listed = {(r["ticker_novo"] if "ticker_novo" in r else r.get("para")): r for r in csv.DictReader(SUCCESSIONS.open(encoding="utf8"))}
    breaks = series.with_columns(pl.col("close").shift(1).over("provider_symbol").alias("previous_close")).filter(
        pl.col("break_reason").is_not_null() & (pl.col("date") >= pl.date(2024, 1, 1))).select(
        "provider_symbol", "date", "source_ticker", "break_reason", "events", "ex_marks", "cash_per_share", "previous_close", "close", "log_gross",
        "adjustment_segment")
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    breaks.write_csv(O / "quebras.csv")
    junctions.write_csv(O / "juncoes_linhagem.csv")
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [RECOVERED_QUOTES, POLICY_V2, EVENTS / "eventos_dinheiro.parquet", EVENTS / "eventos_acoes.parquet", V9_SERIES, SUCCESSIONS]},
        "code": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROOT / "marketdata/services/b3_total_return.py", Path(__file__)]},
        "cutoff": CUTOFF, "chains": CHAINS, "quotes": quote_info, "symbols": series["provider_symbol"].n_unique(), "bars": series.height,
        "bars_by_symbol": series.group_by("provider_symbol").agg(pl.len().alias("bars"), pl.col("date").min().alias("first"), pl.col("date").max().alias("last"),
                                                                pl.col("bdi_alert").sum().alias("bdi58_bars")).sort("provider_symbol").to_dicts(),
        "bound_events": bound.group_by("provider_symbol", "kind", "label").len().sort("provider_symbol", "kind", "label").to_dicts(),
        "identity_with_v9": checks, "junction_threshold_log": JUNCTION, "junctions": junctions.to_dicts(),
        "breaks_since_2024": breaks.select("provider_symbol", "date", "break_reason").to_dicts(), "succession_list_rows": len(listed)}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["bars_by_symbol", "identity_with_v9", "junctions", "breaks_since_2024", "bound_events"]},
                     ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
