"""Série diária de retorno total da B3 do SMLE3 (BR_CVM_023140, Smiles S.A. original) para a revisão v11.2 (tema E21), pela
política de preços v1.

Executar da raiz: python data/research/serie_b3_smiles_v11_2_20261005/construir.py
Cópia adaptada de data/research/serie_b3_fictor_v11_20261004/construir.py (ATOM3), com as mesmas regras e limiares
(marketdata/services/b3_total_return.py, JUMP 0,4, JUNCTION 0,3) e a política v1 (BDI 02, 05, 06, 07 e 08 do round5). Diferenças:
- um único candidato, SMLE3 (data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/candidato_smle3.csv), sem linhagem: a
  substituição SMLE3 -> SMLS3 de 23/10/2017 é a passagem para outro emissor (Smiles Fidelidade, CVM 024252, já no painel) e não
  entra; o SMLS3 não é encadeado;
- eventos em dinheiro: a B3 não devolve os proventos da Smiles S.A. (a consulta "SMILES", código SMLS, só tem os da Smiles
  Fidelidade, com data com a partir de 04/12/2017). Os 15 proventos (14 datas ex) vêm dos avisos aos acionistas e atas do IPE
  da CVM, gravados no esquema dos eventos em dinheiro da B3 em
  data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/proventos_documentados.parquet (13 colunas da B3, lidas aqui;
  as colunas de documentação são ignoradas). Mapa código -> companhia: só SMLE -> BR_CVM_023140;
- eventos em ações: nenhum (a COTAHIST do SMLE3 não tem marca B, G, C ou S); a tabela vazia tem o esquema de stock_events;
- identidade do emissor: a conferência pelo fechamento anterior da B3 seria circular (o fechamento foi tirado da COTAHIST); no
  lugar dela, cada provento documentado deve ficar ligado exatamente ao pregão da data ex do documento, e esse pregão deve ter
  mudança do número de distribuição com a marca ex do tipo (D, J ou R): identidade_documental.csv;
- Yahoo: o SMLE3.SA não existe no Yahoo (consulta diagnóstica da E21, HTTP 404, "symbol may be delisted"); não há janela
  comparável, e o arquivo validacao_yahoo_trimestral.csv é gravado só com o cabeçalho, como na Fictor.
Saídas: cotacoes.parquet, series_b3.parquet, eventos_vinculados.parquet, quebras.csv, identidade_documental.csv,
proventos_sem_registro.csv, saltos_nao_explicados.csv, proventos_repetidos.csv, juncoes_linhagem.csv, validacao_yahoo_trimestral.csv,
manifest.json.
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
QUOTES = O / "cotacoes.parquet"
E21 = ROOT / "data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa"
CASH = E21 / "proventos_documentados.parquet"
CANDIDATES = E21 / "candidato_smle3.csv"
YAHOO_DIAGNOSTIC = E21 / "yahoo_SMLE3.json"
PREVIOUS_SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
                   ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet", ROOT / "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet",
                   ROOT / "data/research/serie_b3_fictor_v11_20261004/series_b3.parquet"]
B3_CASH_COLUMNS = ["code", "trading_name", "typeStock", "dateApproval", "valueCash", "ratio", "corporateAction", "lastDatePriorEx",
                   "dateClosingPricePriorExDate", "closingPricePriorExDate", "quotedPerShares", "corporateActionPrice", "lastDateTimePriorEx"]
MARK = {"DIVIDENDO": "D", "JRS CAP PROPRIO": "J", "REST CAP DIN": "R"}
JUMP = 0.4  # |log daily gross return| above this without a share-ratio event or a break is reported
JUNCTION = 0.3  # |log gross return| at a lineage junction above this is a share exchange (largest rename jump: 0.105)
PERIOD_FROM, PERIOD_TO = "2015-07-01", "2017-10-02"  # pregões das janelas das formações de 2015-06-30 a 2017-06-30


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


def main():
    candidates = pl.read_csv(CANDIDATES, infer_schema_length=0)
    if candidates.height != 1 or candidates["ticker"][0] != "SMLE3" or candidates["predecessor_ticker"][0] is not None:
        raise ValueError("candidato inesperado")
    quotes_manifest = build_quotes(candidates)
    quotes = pl.read_parquet(QUOTES).select(
        "ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw")
    bars = series_bars(candidates, quotes)
    if set(bars["isin"].unique().to_list()) != {candidates["isin"][0]}:
        raise ValueError("barra do SMLE3 com outro ISIN")
    codes = candidates.select("company_id", pl.col("ticker").str.slice(0, 4).alias("code")).unique()
    documented = pl.read_parquet(CASH)
    cash_raw = documented.select(B3_CASH_COLUMNS).join(codes, on="code", how="inner")
    if cash_raw.height != documented.height:
        raise ValueError("provento documentado de outro código")
    cash = cash_events(cash_raw.to_dicts())
    stock = stock_events([{"company_id": "x", "isinCode": "x", "label": "BONIFICACAO", "factor": "0,0", "lastDatePrior": "01/01/2000",
                           "approvedOn": "01/01/2000", "assetIssued": ""}]).clear()  # no stock event: an empty table with the schema
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=JUNCTION)
    series = series.with_columns(pl.lit("b3_cotahist_total_return").alias("price_source"),
                                 (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                 .log().alias("log_gross"))
    # Documentary identity: each documented event is bound to the bar of the ex date stated in its document, with the right mark.
    doc = documented.select(pl.col("data_com").str.to_date().alias("com_date"), pl.col("corporateAction").alias("label"), pl.col("valor_bruto_por_acao").alias("value_per_share"),
                            pl.col("data_ex").str.to_date().alias("ex_documento"), "documento", "ipe_protocolo")
    marks = series.select("date", "ex_marks", "distribution_changed", "dist_number")
    identity = (doc.join(bound.filter(pl.col("kind") == "cash").select("com_date", "label", "value_per_share", pl.col("date").alias("bar_date")),
                         on=["com_date", "label", "value_per_share"], how="left")
                .join(marks, left_on="bar_date", right_on="date", how="left")
                .with_columns((pl.col("bar_date") == pl.col("ex_documento")).fill_null(False).alias("ex_confere"),
                              pl.struct("label", "ex_marks").map_elements(lambda s: MARK[s["label"]] in (s["ex_marks"] or ""), return_dtype=pl.Boolean).alias("marca_confere"))
                .sort("ex_documento", "label"))
    identity.write_csv(O / "identidade_documental.csv")
    if not (identity["ex_confere"].all() and identity["marca_confere"].all() and identity["distribution_changed"].fill_null(False).all()):
        raise ValueError("provento documentado fora do pregão ex ou sem a marca: ver identidade_documental.csv")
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
        raise ValueError("símbolo já existe nas séries das 277, das 58, das 32, das sucessões ou da Fictor")
    if set(series["provider_symbol"].unique().to_list()) != {t + ".B3" for t in candidates["ticker"].to_list()}:
        raise ValueError("série ausente para algum ticker candidato")
    yahoo = json.loads(YAHOO_DIAGNOSTIC.read_text("utf8"))
    pl.DataFrame(schema={"symbol": pl.String, "entry": pl.Date, "exit": pl.Date, "ret_b3": pl.Float64, "ret_yahoo": pl.Float64,
                         "abs_diff": pl.Float64}).write_csv(O / "validacao_yahoo_trimestral.csv")
    in_period = lambda frame: frame.filter(pl.col("date").is_between(pl.lit(PERIOD_FROM).str.to_date(), pl.lit(PERIOD_TO).str.to_date()))
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    bound.write_parquet(O / "eventos_vinculados.parquet")
    breaks.write_csv(O / "quebras.csv")
    unexplained.write_csv(O / "saltos_nao_explicados.csv")
    missing_by_symbol.write_csv(O / "proventos_sem_registro.csv")
    repeated.write_csv(O / "proventos_repetidos.csv")
    junctions.write_csv(O / "juncoes_linhagem.csv")
    outputs = ["cotacoes.parquet", "series_b3.parquet", "eventos_vinculados.parquet", "quebras.csv", "saltos_nao_explicados.csv", "proventos_sem_registro.csv",
               "proventos_repetidos.csv", "juncoes_linhagem.csv", "identidade_documental.csv", "validacao_yahoo_trimestral.csv"]
    manifest = {
        "inputs": {str(p.relative_to(ROOT)).replace("\\", "/"): compute_file_sha256(p) for p in
                   [VISTA / "manifest.json", POLICY_V1, CASH, E21 / "proventos_documentados.csv", CANDIDATES, YAHOO_DIAGNOSTIC, *PREVIOUS_SERIES]},
        "code": {str(p.relative_to(ROOT)).replace("\\", "/"): compute_file_sha256(p) for p in
                 [ROOT / "marketdata/services/b3_total_return.py", Path(__file__), E21 / "proventos.py"]},
        "cotacoes": quotes_manifest,
        "symbols": series["provider_symbol"].n_unique(), "bars": series.height,
        "bars_by_symbol": {r["provider_symbol"]: [r["len"], str(r["first"]), str(r["last"])] for r in series.group_by("provider_symbol").agg(
            pl.len(), pl.col("date").min().alias("first"), pl.col("date").max().alias("last")).sort("provider_symbol").iter_rows(named=True)},
        "bars_in_period": in_period(series).height, "period": [PERIOD_FROM, PERIOD_TO],
        "codes": codes.sort("code").to_dicts(),
        "cash_events_source": "documentados (IPE da CVM), esquema da B3; a B3 não devolve proventos da Smiles S.A.",
        "cash_events": cash.height, "cash_events_source_repeats": int((cash["source_repeats"] - 1).sum()),
        "cash_events_list": cash.with_columns(pl.col("com_date").cast(pl.String), pl.col("approved_on").cast(pl.String)).to_dicts(),
        "stock_events": stock.height,
        "bound_events": bound.with_columns(pl.col("com_date").cast(pl.String), pl.col("date").cast(pl.String)).drop("bar").to_dicts(),
        "segment_breaks": breaks.height, "symbols_with_breaks": breaks["provider_symbol"].n_unique(),
        "segment_breaks_by_reason": breaks.group_by("break_reason").len().sort("break_reason").to_dicts(),
        "segment_breaks_list": breaks.select("date", "break_reason", "ex_marks", "previous_close", "close", "adjustment_segment").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "segment_breaks_in_period": in_period(breaks).select("date", "break_reason", "ex_marks").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "distribution_changes": int(series["distribution_changed"].sum()),
        "distribution_changes_without_bound_event": int((series["distribution_changed"] & series["events"].is_null()).sum()),
        "distribution_changes_list": series.filter(pl.col("distribution_changed")).select("date", "dist_number", "ex_marks", "events", "cash_per_share", "log_gross", "break_reason")
        .with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "cash_marked_bars_without_cash_event": missing_cash.height,
        "documentary_identity": {"events": identity.height, "ex_equal": int(identity["ex_confere"].sum()), "mark_equal": int(identity["marca_confere"].sum())},
        "cash_events_repeated_in_source": int((cash["source_repeats"] > 1).sum()),
        "junction_threshold_log": JUNCTION,
        "jump_threshold_log": JUMP, "jumps": jumps.height, "jumps_unexplained": unexplained.height,
        "jumps_unexplained_list": unexplained.select("date", "previous_close", "close", "log_gross", "events", "ex_marks").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "lineage_junctions": junctions.with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "yahoo_diagnostic": {k: yahoo.get(k) for k in ("symbol", "http_status", "yahoo_error", "serie_existe", "consultado_em", "sha256")},
        "outputs_sha256": {p: compute_file_sha256(O / p) for p in outputs}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("inputs", "code", "outputs_sha256", "cotacoes", "bound_events", "cash_events_list",
                                                                      "distribution_changes_list")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
