"""Séries diárias de retorno total da B3 das companhias novas da v12 (fase 3), pela política de preços v1.

Executar da raiz: python data/research/serie_b3_v12_20261017/construir.py
Cópia adaptada de data/research/serie_b3_v11_20261004/construir.py, com as mesmas regras e limiares
(marketdata/services/b3_total_return.py, JUMP 0,4, JUNCTION 0,3, identidade 5/90%) e a política v1 (BDI 02, 05, 06, 07 e 08).
Uma série por ticker candidato (símbolo <ticker>.B3), inclusive dos que têm série no Yahoo, para conferir cada janela do Yahoo
contra a B3; a formação usa só as dos candidatos sem barras no Yahoo (passo final dos candidatos).
Entradas:
- cotações: a COTAHIST à vista local (data/research/cotahist_vista_v11_20261004/anos), filtro da extração v1;
- eventos: data/research/eventos_b3_v12_20261017 (os 57 códigos das 56) e, para as 3 antecessoras do D1, os eventos dos
  códigos AMBV, GETI e IMCH da coleta das 277 (data/research/eventos_b3_20261002), que não foram consultados de novo;
- candidatos: data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv (linhagem BRIT3 > BRST3) e os tickers das
  antecessoras do D1 que ainda não têm série (AMBV3, GETI4 e IMCH3; AMBV4.B3 e GETI3.B3 já existem nas séries das 277 e são
  reaproveitados no passo final dos candidatos), nas janelas por ISIN de data/research/round17/janelas_ticker_v12.csv.
Nenhum símbolo coincide com séries anteriores (277, 58, v11, Fictor, Smiles e sucessões), que não são regravadas.

Texto original (277):
Regras em marketdata/services/b3_total_return.py. Uma série por candidato (símbolo <ticker>.B3):
linhagens validadas usam os pregões do ticker antigo até o primeiro pregão do novo. Proventos em
dinheiro ligados pela companhia (todos os códigos de 4 letras dos seus tickers) e classe; eventos em
ações, pelo ISIN dos pregões. Eventos que a B3 não registra: quebra de segmento quando o número de distribuição
da COTAHIST muda com marca ex de bonificação/grupamento sem evento em ações registrado, ou de cisão/subscrição;
e na junção de linhagem com |log do retorno bruto| > 0,3 (troca de ações, não renomeação).
Conferências (falham ou são gravadas):
- identidade do emissor: para cada código, o fechamento anterior à data ex informado pela B3 deve ser
  igual ao fechamento bruto da COTAHIST no mesmo dia e classe (falha se < 90% com 5 ou mais pregões);
- cobertura: pregões com mudança do número de distribuição, marca ex de dinheiro (D, J ou R) e nenhum
  provento em dinheiro ligado (provento que a B3 não registra; a série é interrompida nesses pregões);
- saltos: |log do retorno bruto| > 0,4 sem evento de fator nem quebra no pregão;
- repetições: proventos idênticos repetidos na fonte (contados uma vez; podem ser parcelas).
Saídas: series_b3.parquet, eventos_vinculados.parquet, quebras.csv, identidade_emissores.csv,
proventos_sem_registro.csv, saltos_nao_explicados.csv, proventos_repetidos.csv, juncoes_linhagem.csv, manifest.json.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import cash_events, stock_events, total_return
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
QUOTES = O / "cotacoes.parquet"
EVENTS = ROOT / "data/research/eventos_b3_v12_20261017"
EVENTS_277 = ROOT / "data/research/eventos_b3_20261002"
D1_CODES = ["AMBV", "GETI", "IMCH"]
WINDOWS = ROOT / "data/research/round17/janelas_ticker_v12.csv"
D1_NEW = ["AMBV3", "GETI4", "IMCH3"]  # AMBV4.B3 e GETI3.B3 já existem nas séries das 277
CANDIDATES = ROOT / "data/audits/formacao_v12_20261017/candidatos/candidatos_novas_base.csv"
PREVIOUS_SERIES = [ROOT / f"data/research/{n}/series_b3.parquet" for n in ("serie_b3_20261002", "serie_b3_recuperadas_20261003", "serie_b3_v11_20261004",
                                                                         "serie_b3_fictor_v11_20261004", "serie_b3_smiles_v11_2_20261005")]
YAHOO = ROOT / "data/research/precos_yahoo_v12_20261017/precos.parquet"
CALENDAR_V9 = ROOT / "data/audits/formacao_v11_2_20261005/resultado/calendario.parquet"  # calendário da formação v11.2
JUMP = 0.4  # |log daily gross return| above this without a share-ratio event or a break is reported
IDENTITY_MIN, IDENTITY_SHARE = 5, 0.9
JUNCTION = 0.3  # |log gross return| at a lineage junction above this is a share exchange (largest rename jump: 0.105)
SMLS_FIRST = date(2017, 10, 23)


def build_quotes(candidates):
    """cotacoes.parquet: the v1 extraction rule (cotahist_b3_20261002/extrair.py) applied to the local COTAHIST à vista."""
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    allowed_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    tickers = sorted(set(candidates["ticker"].to_list()) | {t for p in candidates["predecessor_ticker"].drop_nulls().to_list() for t in p.split(">")})
    scan = pl.scan_parquet(VISTA / "anos" / "*.parquet").filter(pl.col("ticker").is_in(tickers) & pl.col("market_type_code").is_in(policy["markets"]))
    by_bdi = scan.group_by("bdi_code").agg(pl.len().alias("rows"), pl.col("ticker").unique().sort().alias("tickers")).sort("bdi_code").collect()
    quotes = scan.filter(pl.col("bdi_code").is_in(allowed_bdi)).collect()
    dup = quotes.group_by("ticker", "date").len().filter(pl.col("len") > 1)
    quotes = quotes.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
    quotes.write_parquet(QUOTES, compression="zstd")
    return {"tickers_requested": len(tickers), "tickers_found": quotes["ticker"].n_unique(), "missing_tickers": sorted(set(tickers) - set(quotes["ticker"].to_list())),
            "rows": quotes.height, "first": str(quotes["date"].min()), "last": str(quotes["date"].max()),
            "markets": policy["markets"], "allowed_bdi": allowed_bdi, "ticker_days_with_more_than_one_record": dup.height,
            "rows_by_bdi_all_codes": [{"bdi_code": r["bdi_code"], "rows": r["rows"], "allowed": r["bdi_code"] in allowed_bdi, "tickers": r["tickers"]}
                                      for r in by_bdi.iter_rows(named=True)],
            "rows_by_year": {r["y"]: r["len"] for r in quotes.group_by(pl.col("date").str.slice(0, 4).alias("y")).len().sort("y").iter_rows(named=True)},
            "source_files_sha256": json.loads((VISTA / "manifest.json").read_text("utf8"))["outputs_sha256"]}


def series_bars(candidates, quotes):
    rows = candidates.select("company_id", "ticker", "share_class", "predecessor_ticker").unique().sort("company_id", "ticker")
    if rows["ticker"].is_duplicated().any():
        raise ValueError("Ticker in more than one candidate lineage")
    parts = []
    for r in rows.iter_rows(named=True):
        chain = (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else []) + [r["ticker"]]
        later = None
        for source in reversed(chain):
            bars = quotes.filter(pl.col("ticker") == source)
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                later = bars["date"].min()
                parts.append(bars.with_columns(pl.lit(r["ticker"] + ".B3").alias("provider_symbol"), pl.lit(r["company_id"]).alias("company_id"),
                                               pl.lit(r["share_class"]).alias("share_type"), pl.col("ticker").alias("source_ticker")))
    return pl.concat(parts).sort("provider_symbol", "date")


def yahoo_windows(series):
    """Preliminary check: quarterly windows (last v9 calendar session of each quarter to the last of the next) of every
    ticker with both sources, Yahoo adjusted close against the B3 series (both with volume > 0; B3 in one segment)."""
    calendar = pl.read_parquet(CALENDAR_V9).select("date")
    ends = calendar.group_by(pl.col("date").dt.year().alias("y"), pl.col("date").dt.quarter().alias("q")).agg(pl.col("date").max().alias("entry")).sort("entry")
    ends = ends.with_columns(pl.col("entry").shift(-1).alias("exit")).drop_nulls("exit").select("entry", "exit")
    ends = ends.filter((pl.col("exit") - pl.col("entry")) >= pl.duration(days=60))  # drops the one-session quarter of the cutoff (01/10/2026)
    b3 = series.select(pl.col("provider_symbol").str.replace(r"\.B3$", ".SA").alias("symbol"), "date", pl.col("adjusted_close").alias("b3_adj"),
                       pl.col("volume").alias("b3_vol"), "adjustment_segment")
    yahoo = pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "adjusted_close", "volume"]).filter(
        pl.col("provider_symbol").is_in(b3["symbol"].unique().to_list())).rename({"provider_symbol": "symbol", "adjusted_close": "y_adj", "volume": "y_vol"})
    frame = b3.select("symbol").unique().join(ends, how="cross")
    for end in ["entry", "exit"]:
        frame = (frame.join(b3.rename({"date": end, "b3_adj": "b3_" + end, "b3_vol": "b3v_" + end, "adjustment_segment": "seg_" + end}), on=["symbol", end], how="left")
                 .join(yahoo.rename({"date": end, "y_adj": "y_" + end, "y_vol": "yv_" + end}), on=["symbol", end], how="left"))
    ok = ((pl.col("b3v_entry") > 0) & (pl.col("b3v_exit") > 0) & (pl.col("yv_entry") > 0) & (pl.col("yv_exit") > 0)
          & (pl.col("seg_entry") == pl.col("seg_exit")) & (pl.col("y_entry") > 0) & (pl.col("b3_entry") > 0)).fill_null(False)
    out = frame.filter(ok).with_columns((pl.col("b3_exit") / pl.col("b3_entry") - 1).alias("ret_b3"), (pl.col("y_exit") / pl.col("y_entry") - 1).alias("ret_yahoo"))
    out = out.with_columns((pl.col("ret_b3") - pl.col("ret_yahoo")).abs().alias("abs_diff")).select("symbol", "entry", "exit", "ret_b3", "ret_yahoo", "abs_diff").sort("symbol", "entry")
    bands = {f"ate_{b}": int((out["abs_diff"] <= b).sum()) for b in [0.001, 0.01, 0.05]}
    return out, {"janelas": out.height, "papeis": out["symbol"].n_unique(), **bands,
                 "correlacao": out.select(pl.corr("ret_b3", "ret_yahoo")).item() if out.height > 2 else None,
                 "maiores_diferencas": out.sort("abs_diff", descending=True).head(10).with_columns(pl.col("entry").cast(pl.String), pl.col("exit").cast(pl.String)).to_dicts()}


def d1_candidates():
    """Candidate rows of the D1 predecessors' tickers that still need a series (same columns used here)."""
    w = pl.read_csv(WINDOWS, infer_schema_length=0).filter(pl.col("ticker").is_in(D1_NEW))
    return w.select("company_id", "ticker", pl.when(pl.col("ticker").str.ends_with("3")).then(pl.lit("ON")).otherwise(pl.lit("PN")).alias("share_class"),
                    pl.lit(None, pl.String).alias("predecessor_ticker"))


def main():
    candidates = pl.concat([pl.read_csv(CANDIDATES, infer_schema_length=0).select("company_id", "ticker", "share_class", "predecessor_ticker"),
                            d1_candidates()])
    quotes_manifest = build_quotes(candidates)
    quotes = pl.read_parquet(QUOTES).select(
        "ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw")
    bars = series_bars(candidates, quotes)
    # Company of each four-letter code (tickers and predecessors of the candidates).
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").alias("t")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                      ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique()
    shared = codes.group_by("code").agg(pl.col("company_id").n_unique().alias("n")).filter(pl.col("n") > 1)
    if shared.height:
        raise ValueError("código de 4 letras em mais de uma companhia: " + str(shared.to_dicts()))
    def events(name):
        own = pl.read_parquet(EVENTS / name)
        old = pl.read_parquet(EVENTS_277 / name).filter(pl.col("code").is_in(D1_CODES))
        return pl.concat([own, old], how="diagonal_relaxed").join(codes, on="code", how="inner")
    cash_raw, stock_raw = events("eventos_dinheiro.parquet"), events("eventos_acoes.parquet")
    # Issuer identity: B3's close before the ex date equals the raw COTAHIST close of the same code, class and day.
    number = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
    cot = quotes.select(pl.col("ticker").str.slice(0, 4).alias("code"), "date", pl.col("share_spec").str.split(" ").list.first().alias("typeStock"),
                        "close_raw").unique(["code", "date", "typeStock"])

    def identity_by(date_column, fmt):
        check = cash_raw.select("code", "typeStock", pl.col(date_column).str.to_date(fmt, strict=False).alias("date"),
                                number("closingPricePriorExDate").alias("b3_close")).unique()
        return (check.join(cot, on=["code", "date", "typeStock"], how="left").group_by("code").agg(
            pl.len().alias("records"), pl.col("close_raw").is_not_null().sum().alias("matched"),
            ((pl.col("close_raw") - pl.col("b3_close")).abs() <= 0.005 + 1e-6 * pl.col("close_raw").abs()).sum().alias("equal"))
            .with_columns((pl.col("equal") / pl.col("matched")).alias("equal_share")).sort("code"))
    identity = identity_by("dateClosingPricePriorExDate", "%d/%m/%Y")
    identity.write_csv(O / "identidade_emissores.csv")
    wrong = identity.filter((pl.col("matched") >= IDENTITY_MIN) & (pl.col("equal_share") < IDENTITY_SHARE))
    if wrong.height:
        raise ValueError("Proventos de outro emissor? " + str(wrong.to_dicts()))
    identity_com = identity_by("lastDatePriorEx", "%d/%m/%Y")  # extra: the close on the last "com" date (recorded only)
    identity_com.write_csv(O / "identidade_emissores_data_com.csv")
    cash, stock = cash_events(cash_raw.to_dicts()), stock_events(stock_raw.to_dicts())
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=JUNCTION)
    series = series.with_columns(pl.lit("b3_cotahist_total_return").alias("price_source"),
                                 (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                 .log().alias("log_gross"))
    breaks = series.with_columns(pl.col("close").shift(1).over("provider_symbol").alias("previous_close")).filter(
        pl.col("break_reason").is_not_null()).select(
        "provider_symbol", "date", "source_ticker", "break_reason", "events", "ex_marks", "cash_per_share", "previous_close", "close", "log_gross",
        "adjustment_segment")
    jumps = series.filter(pl.col("log_gross").abs() > JUMP).with_columns(pl.col("events").fill_null("")).select(
        "provider_symbol", "date", "source_ticker", "events", "ex_marks", "ratio_event", "break_reason", "share_ratio", "cash_per_share",
        "close", "log_gross")
    unexplained = jumps.filter(~pl.col("ratio_event") & pl.col("break_reason").is_null())
    previous = series.select("provider_symbol", "date", pl.col("close").shift(1).over("provider_symbol").alias("previous_close"),
                             pl.col("date").shift(1).over("provider_symbol").alias("previous_date"))
    unexplained = unexplained.join(previous, on=["provider_symbol", "date"], how="left")
    cash_labels = "DIVIDENDO|JRS CAP PROPRIO|RENDIMENTO|REST CAP DIN"
    missing_cash = series.filter(pl.col("distribution_changed") & pl.col("ex_marks").str.contains("[DJR]")
                                 & ~pl.col("events").fill_null("").str.contains(cash_labels)
                                 & (pl.col("break_reason").is_null() | (pl.col("break_reason") == "unrecorded_cash_event"))).select(
        "provider_symbol", "date", "source_ticker", "ex_marks", "events", "log_gross")
    missing_by_symbol = (missing_cash.group_by("provider_symbol").agg(pl.len().alias("bars"), pl.col("log_gross").sum().alias("sum_log_gross"))
                         .join(series.filter(pl.col("distribution_changed") & pl.col("ex_marks").str.contains("[DJR]"))
                               .group_by("provider_symbol").len("cash_marked_bars"), on="provider_symbol", how="left").sort("bars", descending=True))
    repeated = (bound.filter((pl.col("kind") == "cash")).join(
        cash.filter(pl.col("source_repeats") > 1).select("company_id", "com_date", "action", "value_per_share", "source_repeats"),
        left_on=["com_date", "label", "value_per_share"], right_on=["com_date", "action", "value_per_share"], how="inner")
        .select("provider_symbol", "date", "label", "value_per_share", "source_repeats").unique())
    junctions = series.filter((pl.col("source_ticker") != pl.col("source_ticker").shift(1).over("provider_symbol")).fill_null(False)).select(
        "provider_symbol", "date", "source_ticker", "close", "log_gross", "events", "break_reason")
    previous_symbols = set()
    for p in PREVIOUS_SERIES:
        previous_symbols |= set(pl.read_parquet(p, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    if set(series["provider_symbol"].unique().to_list()) & previous_symbols:
        raise ValueError("símbolo das novas já existe em séries anteriores")
    if set(series["provider_symbol"].unique().to_list()) != {t + ".B3" for t in candidates["ticker"].to_list()}:
        raise ValueError("série ausente para algum ticker candidato")
    windows, windows_summary = yahoo_windows(series)
    windows.write_csv(O / "validacao_yahoo_trimestral.csv")
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    bound.write_parquet(O / "eventos_vinculados.parquet")
    breaks.write_csv(O / "quebras.csv")
    unexplained.write_csv(O / "saltos_nao_explicados.csv")
    missing_by_symbol.write_csv(O / "proventos_sem_registro.csv")
    repeated.write_csv(O / "proventos_repetidos.csv")
    junctions.write_csv(O / "juncoes_linhagem.csv")
    outputs = ["cotacoes.parquet", "series_b3.parquet", "eventos_vinculados.parquet", "quebras.csv", "saltos_nao_explicados.csv", "proventos_sem_registro.csv",
               "proventos_repetidos.csv", "juncoes_linhagem.csv", "identidade_emissores.csv", "identidade_emissores_data_com.csv", "validacao_yahoo_trimestral.csv"]
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [VISTA / "manifest.json", POLICY_V1, EVENTS / "eventos_dinheiro.parquet", EVENTS / "eventos_acoes.parquet",
                    EVENTS_277 / "eventos_dinheiro.parquet", EVENTS_277 / "eventos_acoes.parquet", CANDIDATES, WINDOWS, YAHOO, CALENDAR_V9]},
        "code": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROOT / "marketdata/services/b3_total_return.py", Path(__file__)]},
        "cotacoes": quotes_manifest,
        "symbols": series["provider_symbol"].n_unique(), "bars": series.height,
        "bars_by_symbol": {r["provider_symbol"]: [r["len"], str(r["first"]), str(r["last"])] for r in series.group_by("provider_symbol").agg(
            pl.len(), pl.col("date").min().alias("first"), pl.col("date").max().alias("last")).sort("provider_symbol").iter_rows(named=True)},
        "cash_events": cash.height, "cash_events_source_repeats": int((cash["source_repeats"] - 1).sum()),
        "cash_events_by_action": cash.group_by("action").len().sort("action").to_dicts(),
        "stock_events": stock.height, "stock_events_by_label": stock.group_by("label", "breaks_series").len().sort("label").to_dicts(),
        "bound_events": bound.group_by("kind", "label").len().sort("kind", "label").to_dicts(),
        "codes_shared_by_companies": shared["code"].to_list(),
        "segment_breaks": breaks.height, "symbols_with_breaks": breaks["provider_symbol"].n_unique(),
        "segment_breaks_by_reason": breaks.group_by("break_reason").len().sort("break_reason").to_dicts(),
        "distribution_changes_without_bound_event": int((series["distribution_changed"] & series["events"].is_null()).sum()),
        "cash_marked_bars_without_cash_event": missing_cash.height,
        "cash_marked_bars_without_cash_event_by_mark": missing_cash.group_by("ex_marks").len().sort("len", descending=True).to_dicts(),
        "issuer_identity": {"codes": identity.height, "codes_checked": int((identity["matched"] >= IDENTITY_MIN).sum()),
                            "minimum_equal_share_checked": identity.filter(pl.col("matched") >= IDENTITY_MIN)["equal_share"].min(),
                            "records_matched": int(identity["matched"].sum()), "records_equal": int(identity["equal"].sum())},
        "issuer_identity_by_com_date": {"codes_with_match": int((identity_com["matched"] > 0).sum()),
                                        "records_matched": int(identity_com["matched"].sum()), "records_equal": int(identity_com["equal"].sum()),
                                        "by_code": identity_com.filter(pl.col("matched") > 0).to_dicts()},
        "cash_events_repeated_in_source": int((cash["source_repeats"] > 1).sum()),
        "junction_threshold_log": JUNCTION,
        "jump_threshold_log": JUMP, "jumps": jumps.height, "jumps_unexplained": unexplained.height,
        "jumps_unexplained_below_one_real": int(((unexplained["close"] < 1) | (unexplained["previous_close"] < 1)).sum()),
        "lineage_junctions": junctions.with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "yahoo_vs_b3_quarterly_windows": windows_summary,
        "outputs_sha256": {p: compute_file_sha256(O / p) for p in outputs}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("inputs", "code", "bars_by_symbol", "outputs_sha256")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
