"""Insumos e regras comuns aos diagnósticos da revisão v9 (pontos 1 e 4 do plano da base v9).

Usado por retornos/diagnosticar.py e proventos/classificar.py (executados da raiz do repositório).
- janelas da formação v9, primeira passada sem correções (data/audits/formacao_v9_20261003/resultado_sem_correcoes);
- séries de retorno total da B3 das 277 e das recuperadas, com a COTAHIST de cada pregão (fator de cotação, BDI);
- proventos em dinheiro da B3 com a contagem de repetições por código de negociação (separa os códigos duplos,
  em que o mesmo provento aparece uma vez em cada código da companhia, das repetições no mesmo código). O mesmo
  pagamento é reconhecido pelo valor por ação com tolerância relativa de 1e-8 (registros quase iguais, como os da BRPR,
  são um só pagamento), e a contagem da série B3 (quantas vezes ela somou o pagamento) é registrada à parte;
- ruído típico do papel: percentis 95 e 99 de |retorno anormal| (log do retorno da série B3 entre pregões negociados
  menos o do Ibovespa no mesmo intervalo) nos 250 pregões do calendário que terminam na data de referência,
  sem pregões com evento, marca ex com mudança de distribuição, quebra ou junção de linhagem;
- teste do movimento bruto entre dois tratamentos do mesmo pregão (raw_test): o movimento apoia um tratamento quando o
  seu resíduo fica dentro da faixa do papel (|resíduo| <= p99) e o do outro o excede em mais que o ruído típico (p95);
  com resíduos de Laplace de escala p95/ln 20, é uma razão de verossimilhança acima de 20. A leitura estrita
  (|resíduo| <= p95 < |outro|) fica como sensibilidade.
"""
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import CASH_FIELDS, _date, _number, cash_events, stock_events
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
FORMATION = ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes"
SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet"]
BOUND = [p.parent / "eventos_vinculados.parquet" for p in SERIES]
QUOTES = [ROOT / "data/research/cotahist_b3_20261002/cotacoes.parquet", ROOT / "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet"]
EVENTS = [ROOT / "data/research/eventos_b3_20261002", ROOT / "data/research/eventos_b3_recuperadas_20261003"]
# Candidates used to build each series (company of each four-letter code), as in the series' construir.py.
CANDIDATES = [ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos.csv",
              ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"]
YAHOO = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
SELECTION = ROOT / "data/research/round14/selecao_335.parquet"
RECOVERED = "recovered_round14_boundary_review"
BENCHMARK = "^BVSP"
NOISE_SESSIONS, NOISE_MIN_BARS = 250, 20
SPECIAL_BDI = ["05", "06", "07", "08", "58"]
KEY = ["company_id", "formation_date"]
VALUE_TOLERANCE = 1e-8  # relative: cash values per share closer than this are the same payment


def recovered_ids():
    sel = pl.read_parquet(SELECTION)
    return sorted(sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list())


def calendar():
    return pl.read_parquet(FORMATION / "calendario.parquet").select("date").sort("date")


def windows():
    """Formation windows (3 months) with ticker, return source and B3 symbol of the same instrument."""
    r = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=KEY + [
        "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "return_yahoo_adj", "return_status", "entry_price_source",
        "technical_available"])
    p = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker"])
    rec = recovered_ids()
    return r.join(p, on=KEY, how="left", validate="1:1").with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.col("provider_symbol")).otherwise(pl.col("ticker") + ".B3").alias("b3_symbol"),
        pl.when(pl.col("company_id").is_in(rec)).then(pl.lit("recuperada")).otherwise(pl.lit("277")).alias("grupo"))


def quotes():
    """COTAHIST rows of both extractions: ticker, date, quote factor, raw specification and BDI code."""
    q = pl.concat([pl.read_parquet(p, columns=["ticker", "date", "quote_factor", "share_spec", "bdi_code"]) for p in QUOTES])
    q = q.with_columns(pl.col("date").str.to_date()).unique(["ticker", "date", "quote_factor", "share_spec", "bdi_code"])
    if q.select("ticker", "date").is_duplicated().any():
        raise ValueError("pregão com duas linhas nas extrações da COTAHIST")
    return q


SERIES_COLUMNS = ["provider_symbol", "date", "company_id", "share_type", "source_ticker", "isin", "close", "close_raw", "adjusted_close", "volume",
                  "adjustment_segment", "price_source", "cash_per_share", "share_ratio", "events", "ex_marks", "dist_number",
                  "distribution_changed", "ratio_event", "cash_event", "break_reason", "log_gross"]


def series(symbols=None):
    """Both B3 series (bars only), with the COTAHIST quote factor/specification/BDI of each bar and the previous bar."""
    parts = []
    for path in SERIES:
        s = pl.read_parquet(path, columns=SERIES_COLUMNS + (["bdi_alert"] if "recuperadas" in str(path) else []))
        if "bdi_alert" not in s.columns:
            s = s.with_columns(pl.lit(False).alias("bdi_alert"))
        parts.append(s)
    s = pl.concat(parts)
    if symbols is not None:
        s = s.filter(pl.col("provider_symbol").is_in(symbols))
    if s.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("símbolo B3 repetido nas duas séries")
    s = s.join(quotes().rename({"ticker": "source_ticker"}), on=["source_ticker", "date"], how="left").sort("provider_symbol", "date")
    previous = {c: pl.col(c).shift(1).over("provider_symbol") for c in ["date", "close", "close_raw", "quote_factor", "dist_number", "source_ticker", "ex_marks"]}
    return s.with_columns(**{"prev_" + c: e for c, e in previous.items()}).with_columns(
        (pl.col("prev_source_ticker").is_not_null() & (pl.col("source_ticker") != pl.col("prev_source_ticker"))).alias("junction"),
        pl.col("ex_marks").shift(-1).over("provider_symbol").alias("next_ex_marks"),
        ((pl.col("source_ticker").shift(-1).over("provider_symbol") == pl.col("source_ticker"))
         & (pl.col("dist_number").shift(-1).over("provider_symbol") == pl.col("dist_number"))).fill_null(False).alias("next_same_distribution"))


def benchmark():
    b = pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "adjusted_close"]).filter(pl.col("provider_symbol") == BENCHMARK)
    return b.select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")


def with_benchmark_span(bars, ibov):
    """Log return of the benchmark from the previous bar date to the bar date (as-of backward on both ends)."""
    look = ibov.sort("date")
    out = bars.with_row_index("_r").sort("date").join_asof(look.rename({"date": "_d1", "ibov": "_i1"}), left_on="date", right_on="_d1", strategy="backward")
    out = out.with_columns(pl.col("prev_date").fill_null(pl.col("date")).alias("_p")).sort("_p").join_asof(
        look.rename({"date": "_d0", "ibov": "_i0"}), left_on="_p", right_on="_d0", strategy="backward")
    return out.sort("_r").with_columns(pl.when(pl.col("prev_date").is_not_null()).then((pl.col("_i1") / pl.col("_i0")).log()).alias("market_log")).drop(
        "_r", "_p", "_d1", "_i1", "_d0", "_i0")


def noise(bars, cal, end, exclude=()):
    """Typical noise of one symbol: percentiles 95 and 99 of |abnormal log return| (bars with ``market_log``) over the
    NOISE_SESSIONS calendar sessions ending at ``end``, excluding bars with events, ex marks on a distribution change,
    breaks, junctions and the dates in ``exclude``. None when fewer than NOISE_MIN_BARS bars remain."""
    days = cal.filter(pl.col("date") <= end).tail(NOISE_SESSIONS)
    b = bars.filter(pl.col("date").is_between(days["date"][0], end) & (pl.col("volume") > 0) & ~pl.col("date").is_in(list(exclude))
                    & pl.col("events").is_null() & pl.col("break_reason").is_null() & ~pl.col("junction")
                    & ~(pl.col("distribution_changed") & (pl.col("ex_marks").fill_null("") != ""))) if days.height else bars.clear()
    a = b.select((pl.col("log_gross") - pl.col("market_log")).abs().alias("a")).drop_nulls().filter(pl.col("a").is_finite())["a"]
    ok = a.len() >= NOISE_MIN_BARS
    return {"p95": float(a.quantile(0.95, "linear")) if ok else None, "p99": float(a.quantile(0.99, "linear")) if ok else None, "n": a.len()}


def raw_test(e_one, e_other, level):
    """Raw-move test between two treatments of the same day (abnormal returns ``e_one`` and ``e_other``) given the noise
    ``level`` ({"p95", "p99"}). The raw move supports ``one`` when its residual is within the security's range (|e_one| <= p99)
    and the other's residual exceeds it by more than the typical noise (|e_other| - |e_one| > p95): with Laplace-distributed
    residuals of scale p95/ln 20, a likelihood ratio above 20. Returns "one", "other" or None; also the strict reading
    (|e_one| <= p95 < |e_other|), kept as a sensitivity."""
    if e_one is None or e_other is None or level is None or level["p95"] is None:
        return None, None
    p95, p99 = level["p95"], level["p99"]
    main = ("one" if abs(e_other) - abs(e_one) > p95 and abs(e_one) <= p99 else
            "other" if abs(e_one) - abs(e_other) > p95 and abs(e_other) <= p99 else None)
    strict = ("one" if abs(e_one) <= p95 < abs(e_other) else "other" if abs(e_other) <= p95 < abs(e_one) else None)
    return main, strict


def raw_cash(index):
    """B3 cash records of one series build (0 = 277, 1 = recovered) with the company of each code, as in its construir.py."""
    candidates = pl.read_csv(CANDIDATES[index], infer_schema_length=0)
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").alias("t")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                      ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique()
    cash = pl.read_parquet(EVENTS[index] / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    stock = pl.read_parquet(EVENTS[index] / "eventos_acoes.parquet").join(codes, on="code", how="inner")
    return cash, stock


PAYMENT = ["company_id", "share_type", "action", "com_date"]


def cash_repeats():
    """One row per exact cash value per share of the B3 source (company, share type, action, last com date,
    value_per_share), with the payment it belongs to: values of the same (company, share type, action, com date) whose
    relative distance to the previous sorted value is at most VALUE_TOLERANCE form one payment (``value_ref`` = its
    smallest value). Per payment: source ``records``, ``codes``/``code_list``, ``k`` = the largest number of records in
    one code, and ``counted`` = distinct events the series built from it (one per distinct set of CASH_FIELDS, as
    b3_total_return.cash_events groups them), i.e. how many times the series adds the payment. The payment repeats in
    the same code when k > 1; it is a double code when records > 1 and k == 1 (one record per code)."""
    frames = []
    for index in range(2):
        cash, _ = raw_cash(index)
        cash = cash.with_columns(pl.col("typeStock").alias("share_type"), pl.col("corporateAction").alias("action"),
                                 _date("lastDatePriorEx").alias("com_date"),
                                 (_number("valueCash") / pl.col("quotedPerShares").cast(pl.Float64)).alias("value_per_share"))
        values = cash.select(PAYMENT + ["value_per_share"]).unique().sort(PAYMENT + ["value_per_share"])
        previous = pl.col("value_per_share").shift(1).over(PAYMENT)
        new = previous.is_null() | ((pl.col("value_per_share") - previous).abs()
                                    > VALUE_TOLERANCE * pl.max_horizontal(pl.col("value_per_share").abs(), previous.abs()))
        values = values.with_columns(new.cast(pl.Int64).cum_sum().over(PAYMENT).alias("_payment")).with_columns(
            pl.col("value_per_share").min().over(PAYMENT + ["_payment"]).alias("value_ref")).drop("_payment")
        cash = cash.join(values, on=PAYMENT + ["value_per_share"], how="left", validate="m:1")
        group = PAYMENT + ["value_ref"]
        per_code = cash.group_by(group + ["code"]).agg(pl.len().alias("n"))
        payment = per_code.group_by(group).agg(pl.col("n").sum().alias("records"), pl.col("n").max().alias("k"),
                                               pl.col("code").n_unique().alias("codes"), pl.col("code").sort().str.join("/").alias("code_list"))
        counted = cash.unique(["company_id"] + CASH_FIELDS).group_by(group).agg(pl.len().alias("counted"))
        frames.append(values.join(payment, on=group, how="left").join(counted, on=group, how="left"))
    out = pl.concat(frames).unique()
    if out.select(PAYMENT + ["value_per_share"]).is_duplicated().any():
        raise ValueError("mesmo provento com contagens diferentes nas duas extrações")
    if out.filter(pl.col("counted") > pl.col("k")).height:
        raise ValueError("série contou um provento mais vezes que o maior número de registros num código")
    return out.with_columns(pl.col("records", "k", "codes", "counted").cast(pl.Int64))


def link_repeats(bound, keys, repeats):
    """Cash events bound by the series (one row per event it added; ``bound`` from eventos_vinculados.parquet) with
    their payment in ``repeats`` (cash_repeats). ``keys``: provider_symbol, company_id, share_type. Checks that every
    bound event has a source payment and that the series added each payment ``counted`` times on its bar."""
    linked = bound.filter(pl.col("kind") == "cash").join(keys, on="provider_symbol").join(
        repeats.rename({"action": "label"}), on=["company_id", "share_type", "label", "com_date", "value_per_share"], how="left")
    if linked["records"].null_count():
        raise ValueError("provento vinculado sem registro na fonte")
    n = linked.group_by("provider_symbol", "date", "label", "com_date", "value_ref").agg(pl.len().alias("_n"), pl.col("counted").first())
    if n.filter(pl.col("_n") != pl.col("counted")).height:
        raise ValueError("contagem da série diferente dos eventos distintos da fonte")
    return linked


def event_tables(index):
    """cash_events / stock_events of one series build, for b3_total_return.total_return."""
    cash, stock = raw_cash(index)
    return cash_events(cash.to_dicts()), stock_events(stock.to_dicts())


def fmt(x, digits=4):
    """Number in Portuguese notation for the evidence texts."""
    if x is None:
        return "—"
    return f"{x:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def sha(paths):
    return {str(Path(p).resolve().relative_to(ROOT)): compute_file_sha256(p) for p in paths}
