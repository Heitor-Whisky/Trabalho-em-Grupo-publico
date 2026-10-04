"""Séries diárias de retorno total da B3 das 58 companhias recuperadas na round14 (etapa 7c da base v9).

Cópia de data/research/serie_b3_20261002/construir.py (as séries das 277), com as mesmas regras e limiares
(marketdata/services/b3_total_return.py, JUMP 0,4, JUNCTION 0,3, identidade 5/90%). Só mudam as entradas:
data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet (com o BDI 58 aceito, com alerta),
data/research/eventos_b3_recuperadas_20261003 e os candidatos de base das recuperadas
(data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv). As séries levam bdi_code e bdi_alert;
alertas_bdi58.parquet resume, por símbolo, os trechos de pregões BDI 58 (para o alerta por janela do ponto 4 do plano).
Nenhum símbolo coincide com as séries das 277, que não são lidas nem regravadas.

Texto original:
Séries diárias de retorno total da B3 (COTAHIST + proventos da B3) para os papéis candidatos.

Executar da raiz: python data/research/serie_b3_recuperadas_20261003/construir.py
Insumos: data/research/cotahist_b3_20261002/cotacoes.parquet (pregões sem ajuste),
data/research/eventos_b3_20261002/{eventos_dinheiro,eventos_acoes}.parquet (respostas da B3) e
data/audits/formacao_v6_20261002/candidatos/candidatos.csv (papéis e linhagens validadas).
Regras em marketdata/services/b3_total_return.py. Uma série por candidato (símbolo <ticker>.B3):
linhagens validadas usam os pregões do ticker antigo até o primeiro pregão do novo. Proventos em
dinheiro ligados pela companhia (todos os códigos de 4 letras dos seus tickers) e classe; eventos em
ações, pelo ISIN dos pregões. Eventos que a B3 não registra: quebra de segmento quando o número de distribuição
da COTAHIST muda com marca ex de bonificação/grupamento sem evento em ações registrado, ou de cisão/subscrição;
e na junção de linhagem com |log do retorno bruto| > 0,3 (troca de ações, não renomeação).
Todas as séries são geradas (inclusive de papéis com Yahoo) para validação.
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
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import cash_events, stock_events, total_return
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
QUOTES = ROOT / "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"
EVENTS = ROOT / "data/research/eventos_b3_recuperadas_20261003"
CANDIDATES = ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"
V8_SERIES = ROOT / "data/research/serie_b3_20261002/series_b3.parquet"
JUMP = 0.4  # |log daily gross return| above this without a share-ratio event or a break is reported
IDENTITY_MIN, IDENTITY_SHARE = 5, 0.9
JUNCTION = 0.3  # |log gross return| at a lineage junction above this is a share exchange (largest rename jump: 0.105)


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
    quotes = pl.read_parquet(QUOTES).select(
        "ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
        pl.col("volume").alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec", "dist_number", "close_raw", "bdi_code", "bdi_alert")
    bars = series_bars(candidates, quotes)
    # Company of each four-letter code (tickers and predecessors of the candidates).
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").alias("t")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                      ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique()
    shared = codes.group_by("code").agg(pl.col("company_id").n_unique().alias("n")).filter(pl.col("n") > 1)
    if shared.height:
        raise ValueError("código de 4 letras em mais de uma companhia: " + str(shared.to_dicts()))
    cash_raw = pl.read_parquet(EVENTS / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    stock_raw = pl.read_parquet(EVENTS / "eventos_acoes.parquet").join(codes, on="code", how="inner")
    # Issuer identity: B3's close before the ex date equals the raw COTAHIST close of the same code, class and day.
    number = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
    check = cash_raw.select("code", "typeStock", pl.col("dateClosingPricePriorExDate").str.to_date("%d/%m/%Y", strict=False).alias("date"),
                            number("closingPricePriorExDate").alias("b3_close")).unique()
    cot = quotes.select(pl.col("ticker").str.slice(0, 4).alias("code"), "date", pl.col("share_spec").str.split(" ").list.first().alias("typeStock"),
                        "close_raw").unique(["code", "date", "typeStock"])
    identity = (check.join(cot, on=["code", "date", "typeStock"], how="left").group_by("code").agg(
        pl.len().alias("records"), pl.col("close_raw").is_not_null().sum().alias("matched"),
        ((pl.col("close_raw") - pl.col("b3_close")).abs() <= 0.005 + 1e-6 * pl.col("close_raw").abs()).sum().alias("equal"))
        .with_columns((pl.col("equal") / pl.col("matched")).alias("equal_share")).sort("code"))
    identity.write_csv(O / "identidade_emissores.csv")
    wrong = identity.filter((pl.col("matched") >= IDENTITY_MIN) & (pl.col("equal_share") < IDENTITY_SHARE))
    if wrong.height:
        raise ValueError("Proventos de outro emissor? " + str(wrong.to_dicts()))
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
        "provider_symbol", "date", "source_ticker", "close", "log_gross", "events")
    v8_symbols = set(pl.read_parquet(V8_SERIES, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    if set(series["provider_symbol"].unique().to_list()) & v8_symbols:
        raise ValueError("símbolo das recuperadas já existe nas séries da v8")
    runs = (series.filter(pl.col("bdi_alert")).sort("provider_symbol", "date")
            .with_columns((pl.col("date").cum_count().over("provider_symbol")).alias("_n"))
            .join(series.select("provider_symbol", "date").with_columns(pl.col("date").cum_count().over("provider_symbol").alias("_k")),
                  on=["provider_symbol", "date"])
            .with_columns((pl.col("_k") - pl.col("_n")).alias("_run"))
            .group_by("provider_symbol", "source_ticker", "_run").agg(pl.col("date").min().alias("first"), pl.col("date").max().alias("last"),
                                                                       pl.len().alias("bars")).drop("_run").sort("provider_symbol", "first"))
    runs.write_parquet(O / "alertas_bdi58.parquet")
    series.drop("share_spec").write_parquet(O / "series_b3.parquet", compression="zstd")
    bound.write_parquet(O / "eventos_vinculados.parquet")
    breaks.write_csv(O / "quebras.csv")
    unexplained.write_csv(O / "saltos_nao_explicados.csv")
    missing_by_symbol.write_csv(O / "proventos_sem_registro.csv")
    repeated.write_csv(O / "proventos_repetidos.csv")
    junctions.write_csv(O / "juncoes_linhagem.csv")
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [QUOTES, EVENTS / "eventos_dinheiro.parquet", EVENTS / "eventos_acoes.parquet", CANDIDATES]},
        "code": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROOT / "marketdata/services/b3_total_return.py", Path(__file__)]},
        "symbols": series["provider_symbol"].n_unique(), "bars": series.height,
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
                            "minimum_equal_share_checked": identity.filter(pl.col("matched") >= IDENTITY_MIN)["equal_share"].min()},
        "cash_events_repeated_in_source": int((cash["source_repeats"] > 1).sum()),
        "junction_threshold_log": JUNCTION,
        "jump_threshold_log": JUMP, "jumps": jumps.height, "jumps_unexplained": unexplained.height,
        "jumps_unexplained_below_one_real": int(((unexplained["close"] < 1) | (unexplained["previous_close"] < 1)).sum()),
        "lineage_junctions": junctions.height,
        "bdi58_bars": int(series["bdi_alert"].sum()), "bdi58_runs": runs.height, "bdi58_symbols": runs["provider_symbol"].n_unique()}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("inputs", "code")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
