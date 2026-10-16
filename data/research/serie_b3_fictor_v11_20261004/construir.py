"""Série diária de retorno total da B3 do ATOM3 (BR_CVM_015423, Atom; depois Fictor) para a formação v11, pela política de preços v1.

Executar da raiz: python data/research/serie_b3_fictor_v11_20261004/construir.py
Cópia adaptada de data/research/serie_b3_v11_20261004/construir.py (as 32 companhias novas), com as mesmas regras e limiares
(marketdata/services/b3_total_return.py, JUMP 0,4, JUNCTION 0,3, identidade 5/90%) e a política v1 (BDI 02, 05, 06, 07 e 08 do
round5, sem bdi_alert). Diferenças:
- um único candidato, ATOM3 (data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv), sem linhagem:
  a sucessão ATOM3 -> FICT3 da aba é posterior ao período da companhia (recusada nos candidatos) e o ATED3 é outro emissor;
- eventos: data/research/eventos_b3_fictor_v11_20261004. Os códigos auxiliares FICT e FASA (mesmo emissor, CVM 015423,
  posteriores ao período) entram no mapa código -> companhia, para que os registros deles passem pela junção; as três
  consultas devolveram os mesmos 3 dividendos, que cash_events conta uma vez (source_repeats = 3);
- identidade do emissor: além da conferência por código (que não alcança FICT e FASA, sem pregão nas datas), uma conferência
  por companhia: o fechamento anterior informado pela B3 em cada registro contra o fechamento bruto do ATOM3 no mesmo dia
  (esperado: todos iguais);
- comparação Yahoo x B3: com a coleta data/research/precos_yahoo_fictor_v11_20261004 (ATOM3.SA não encontrado; FICT3.SA só a
  partir de 17/07/2026), as janelas comparáveis são nenhuma; o arquivo é gravado com o cabeçalho;
- DIAGNÓSTICO, não usado como fonte: a bonificação de 0,1390451617 ação nova por ação (AGO/AGE de 29/04/2022, ex em
  02/05/2022) não está no cadastro da B3 (stockDividends vazio) e, pela regra, vira quebra de segmento
  (unrecorded_stock_event) em 02/05/2022, como a bonificação do PORT3 em 2022 nas 32. Para a proposta de correção documental
  (feita nos candidatos), a série é recalculada com esse evento no formato da B3 (BONIFICACAO, fator 13,90451617%, data com
  29/04/2022, ISIN BRATOMACNOR1), fonte FRE 2022 v5 (CVM 015423, documento 125676), quadro 796, item 3.3, guardado na E12.
  Saída à parte: series_b3_bonificacao_documental.parquet.
Saídas: cotacoes.parquet, series_b3.parquet, eventos_vinculados.parquet, quebras.csv, identidade_emissores.csv,
identidade_emissores_data_com.csv, identidade_companhia.csv, proventos_sem_registro.csv, saltos_nao_explicados.csv,
proventos_repetidos.csv, juncoes_linhagem.csv, validacao_yahoo_trimestral.csv, series_b3_bonificacao_documental.parquet,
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
EVENTS = ROOT / "data/research/eventos_b3_fictor_v11_20261004"
CANDIDATES = ROOT / "data/audits/formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv"
PREVIOUS_SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
                   ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet", ROOT / "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet"]
YAHOO = ROOT / "data/research/precos_yahoo_fictor_v11_20261004/precos.parquet"
CALENDAR_V9 = ROOT / "data/audits/formacao_v9_20261003/resultado/calendario.parquet"
E12 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E12_fictor_atom"
FRE_2022 = E12 / "fontes/fre_2022_v5_doc125676.zip"
FRE_2022_TEXT = E12 / "textos/fre_2022_v5_doc125676.txt"
JUMP = 0.4  # |log daily gross return| above this without a share-ratio event or a break is reported
IDENTITY_MIN, IDENTITY_SHARE = 5, 0.9
JUNCTION = 0.3  # |log gross return| at a lineage junction above this is a share exchange (largest rename jump: 0.105)
PERIOD_FROM, PERIOD_TO = "2019-06-28", "2024-12-10"  # pregões necessários às formações de 2020-06-30 a 2024-06-30
# The bonus approved on 29/04/2022 (FRE 2022 v5, quadro 796, item 3.3), in B3's GetListedSupplementCompany format.
DOCUMENTED_BONUS = {"isinCode": "BRATOMACNOR1", "label": "BONIFICACAO", "factor": "13,90451617", "lastDatePrior": "29/04/2022",
                    "approvedOn": "29/04/2022", "assetIssued": "BRATOMACNOR1"}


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
    """Preliminary check (the same as in the 32): quarterly windows (last v9 calendar session of each quarter to the last of the
    next) with both sources, Yahoo adjusted close against the B3 series (both with volume > 0; B3 in one segment)."""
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
                 "simbolos_yahoo_da_coleta": sorted(pl.read_parquet(YAHOO, columns=["provider_symbol"])["provider_symbol"].unique().to_list()),
                 "maiores_diferencas": out.sort("abs_diff", descending=True).head(10).with_columns(pl.col("entry").cast(pl.String), pl.col("exit").cast(pl.String)).to_dicts()}


def main():
    candidates = pl.read_csv(CANDIDATES, infer_schema_length=0)
    quotes_manifest = build_quotes(candidates)
    quotes = pl.read_parquet(QUOTES).select(
        "ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw")
    bars = series_bars(candidates, quotes)
    # Company of each four-letter code: the candidate's tickers and predecessors plus the auxiliary codes of the same issuer.
    issuers = pl.read_parquet(EVENTS / "emissores.parquet")
    auxiliary = issuers.filter(pl.col("role") == "auxiliar_mesmo_emissor").select("company_id", "code")
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").str.slice(0, 4).alias("code")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")
                       .select("company_id", pl.col("t").str.slice(0, 4).alias("code")),
                       auxiliary]).unique()
    shared = codes.group_by("code").agg(pl.col("company_id").n_unique().alias("n")).filter(pl.col("n") > 1)
    if shared.height or set(codes["company_id"].to_list()) != set(candidates["company_id"].to_list()):
        raise ValueError("código de 4 letras em mais de uma companhia ou de outra companhia: " + str(codes.to_dicts()))
    cash_raw = pl.read_parquet(EVENTS / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    stock_path = EVENTS / "eventos_acoes.parquet"
    stock_raw = pl.read_parquet(stock_path).join(codes, on="code", how="inner") if pl.read_parquet(stock_path).width else pl.DataFrame()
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
    # Company-level identity (all codes, including the auxiliary ones): B3's prior close against the candidate's raw close.
    atom = cot.filter(pl.col("code") == candidates["ticker"][0][:4]).drop("code")
    company_check = (cash_raw.select("code", "typeStock", "corporateAction", "valueCash", "lastDatePriorEx",
                                     pl.col("dateClosingPricePriorExDate").str.to_date("%d/%m/%Y", strict=False).alias("date"),
                                     number("closingPricePriorExDate").alias("b3_close"))
                     .join(atom, on=["date", "typeStock"], how="left")
                     .with_columns(((pl.col("close_raw") - pl.col("b3_close")).abs() <= 0.005 + 1e-6 * pl.col("close_raw").abs()).alias("equal"))
                     .sort("date", "code"))
    company_check.write_csv(O / "identidade_companhia.csv")
    if not company_check["equal"].fill_null(False).all():
        raise ValueError("provento da B3 com fechamento anterior diferente do ATOM3: ver identidade_companhia.csv")
    cash = cash_events(cash_raw.to_dicts())
    stock = stock_events(stock_raw.to_dicts()) if stock_raw.height else stock_events([{"company_id": "x", **DOCUMENTED_BONUS}]).clear()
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
        raise ValueError("símbolo já existe nas séries das 277, das 58, das 32 ou das sucessões da v11")
    if set(series["provider_symbol"].unique().to_list()) != {t + ".B3" for t in candidates["ticker"].to_list()}:
        raise ValueError("série ausente para algum ticker candidato")
    windows, windows_summary = yahoo_windows(series)
    windows.write_csv(O / "validacao_yahoo_trimestral.csv")
    # Diagnostic (not a price source): the same series with the bonus documented in the FRE 2022 v5, item 3.3.
    if DOCUMENTED_BONUS["isinCode"] in (stock_raw["isinCode"].to_list() if stock_raw.height else []):
        raise ValueError("a B3 já registra um evento em ações do ATOM3: rever o diagnóstico documental")
    documented = stock_events([*stock_raw.to_dicts(), {"company_id": candidates["company_id"][0], **DOCUMENTED_BONUS}])
    series_doc, bound_doc = total_return(bars, cash, documented, marker_breaks=True, junction_break_log=JUNCTION)
    series_doc = series_doc.with_columns(pl.lit("b3_cotahist_total_return_bonificacao_documental").alias("price_source"),
                                         (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share")))
                                         .log().alias("log_gross"))
    in_period = lambda frame: frame.filter(pl.col("date").is_between(pl.lit(PERIOD_FROM).str.to_date(), pl.lit(PERIOD_TO).str.to_date()))
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    series_doc.drop("share_spec").write_parquet(O / "series_b3_bonificacao_documental.parquet", compression="zstd")
    bound.write_parquet(O / "eventos_vinculados.parquet")
    breaks.write_csv(O / "quebras.csv")
    unexplained.write_csv(O / "saltos_nao_explicados.csv")
    missing_by_symbol.write_csv(O / "proventos_sem_registro.csv")
    repeated.write_csv(O / "proventos_repetidos.csv")
    junctions.write_csv(O / "juncoes_linhagem.csv")
    bar_view = lambda frame: frame.select("date", "close", "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "adjustment_segment", "log_gross")
    outputs = ["cotacoes.parquet", "series_b3.parquet", "eventos_vinculados.parquet", "quebras.csv", "saltos_nao_explicados.csv", "proventos_sem_registro.csv",
               "proventos_repetidos.csv", "juncoes_linhagem.csv", "identidade_emissores.csv", "identidade_emissores_data_com.csv", "identidade_companhia.csv",
               "validacao_yahoo_trimestral.csv", "series_b3_bonificacao_documental.parquet"]
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                   [VISTA / "manifest.json", POLICY_V1, EVENTS / "eventos_dinheiro.parquet", EVENTS / "eventos_acoes.parquet", EVENTS / "emissores.parquet",
                    CANDIDATES, YAHOO, CALENDAR_V9, FRE_2022, FRE_2022_TEXT]},
        "code": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROOT / "marketdata/services/b3_total_return.py", Path(__file__)]},
        "cotacoes": quotes_manifest,
        "symbols": series["provider_symbol"].n_unique(), "bars": series.height,
        "bars_by_symbol": {r["provider_symbol"]: [r["len"], str(r["first"]), str(r["last"])] for r in series.group_by("provider_symbol").agg(
            pl.len(), pl.col("date").min().alias("first"), pl.col("date").max().alias("last")).sort("provider_symbol").iter_rows(named=True)},
        "bars_in_period": in_period(series).height, "period": [PERIOD_FROM, PERIOD_TO],
        "codes": codes.sort("code").to_dicts(),
        "cash_events": cash.height, "cash_events_source_repeats": int((cash["source_repeats"] - 1).sum()),
        "cash_events_list": cash.with_columns(pl.col("com_date").cast(pl.String), pl.col("approved_on").cast(pl.String)).to_dicts(),
        "stock_events": stock.height, "stock_events_by_label": stock.group_by("label", "breaks_series").len().sort("label").to_dicts() if stock.height else [],
        "bound_events": bound.with_columns(pl.col("com_date").cast(pl.String), pl.col("date").cast(pl.String)).drop("bar").to_dicts(),
        "codes_shared_by_companies": shared["code"].to_list(),
        "segment_breaks": breaks.height, "symbols_with_breaks": breaks["provider_symbol"].n_unique(),
        "segment_breaks_by_reason": breaks.group_by("break_reason").len().sort("break_reason").to_dicts(),
        "segment_breaks_list": breaks.select("date", "break_reason", "ex_marks", "previous_close", "close", "adjustment_segment").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "segment_breaks_in_period": in_period(breaks).select("date", "break_reason", "ex_marks").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "distribution_changes_without_bound_event": int((series["distribution_changed"] & series["events"].is_null()).sum()),
        "distribution_changes_list": series.filter(pl.col("distribution_changed")).select("date", "dist_number", "ex_marks", "events", "break_reason")
        .with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "cash_marked_bars_without_cash_event": missing_cash.height,
        "issuer_identity": {"codes": identity.height, "codes_checked": int((identity["matched"] >= IDENTITY_MIN).sum()),
                            "minimum_equal_share_checked": identity.filter(pl.col("matched") >= IDENTITY_MIN)["equal_share"].min() if identity.height else None,
                            "records_matched": int(identity["matched"].sum()), "records_equal": int(identity["equal"].sum()),
                            "by_code": identity.to_dicts()},
        "issuer_identity_by_com_date": {"codes_with_match": int((identity_com["matched"] > 0).sum()),
                                        "records_matched": int(identity_com["matched"].sum()), "records_equal": int(identity_com["equal"].sum()),
                                        "by_code": identity_com.filter(pl.col("matched") > 0).to_dicts()},
        "issuer_identity_by_company": {"records": company_check.height, "matched": int(company_check["close_raw"].is_not_null().sum()),
                                       "equal": int(company_check["equal"].fill_null(False).sum())},
        "cash_events_repeated_in_source": int((cash["source_repeats"] > 1).sum()),
        "junction_threshold_log": JUNCTION,
        "jump_threshold_log": JUMP, "jumps": jumps.height, "jumps_unexplained": unexplained.height,
        "jumps_unexplained_list": unexplained.select("date", "previous_close", "close", "log_gross", "events", "ex_marks").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "jumps_unexplained_below_one_real": int(((unexplained["close"] < 1) | (unexplained["previous_close"] < 1)).sum()),
        "lineage_junctions": junctions.with_columns(pl.col("date").cast(pl.String)).to_dicts(),
        "yahoo_vs_b3_quarterly_windows": windows_summary,
        "documented_bonus": {"event": DOCUMENTED_BONUS, "source": str(FRE_2022.relative_to(ROOT)), "source_sha256": compute_file_sha256(FRE_2022),
                             "text": str(FRE_2022_TEXT.relative_to(ROOT)), "text_line": 2522, "quadro": "796 (item 3.3, eventos subsequentes)",
                             "bars_around": bar_view(series_doc.filter(pl.col("date").is_between(pl.date(2022, 4, 28), pl.date(2022, 5, 4)))).with_columns(pl.col("date").cast(pl.String)).to_dicts(),
                             "same_bars_official_series": bar_view(series.filter(pl.col("date").is_between(pl.date(2022, 4, 28), pl.date(2022, 5, 4)))).with_columns(pl.col("date").cast(pl.String)).to_dicts(),
                             "segment_breaks_in_period": in_period(series_doc.filter(pl.col("break_reason").is_not_null())).select("date", "break_reason").with_columns(pl.col("date").cast(pl.String)).to_dicts(),
                             "bound_events": bound_doc.with_columns(pl.col("com_date").cast(pl.String), pl.col("date").cast(pl.String)).drop("bar").to_dicts()},
        "outputs_sha256": {p: compute_file_sha256(O / p) for p in outputs}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("inputs", "code", "outputs_sha256", "cotacoes", "documented_bonus", "bound_events",
                                                                      "distribution_changes_list")}, ensure_ascii=False, default=str))
    print(json.dumps(manifest["documented_bonus"]["bars_around"], ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
