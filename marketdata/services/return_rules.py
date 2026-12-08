"""Rules that pick the price source of a formation window (decisions of 08/12/2026, second stress battery, PENDENCIAS 0q).

Pure functions: frames in, frames out. Their output rows are ``inputs.return_corrections`` of the formation
(``formation_panel.apply_return_corrections``), so the formation code does not change; a run applies a rule by building its
corrections with these functions and passing the table in its configuration.

- ``b3_window_corrections`` (B3 and B4): a provider (Yahoo) window takes the B3 total return when the B3 series is complete over
  the window (both ends with an adjusted close and B3 volume, one adjustment segment, no break inside) and either the two sources
  differ by more than ``AGREE`` (1 p.p., decision B3: "B3 quando a série for completa") or the window holds a B3 cash event above
  ``CASH_LIMIT`` of the previous close (decision B4: the provider's ex-day formula reinvests the cash, so a large distribution is
  recomputed with the B3 close and cash; the B3 series must be built with ``cash_formula="canonical"``). Where the B3 series is not
  complete the window stays on the provider and is listed with the reason (``kept``), marked in the base through ``row_flags``.
- ``delisting_corrections`` (B1): the window in which the share leaves the exchange enters with the value the shareholder received, proved
  by a document listed in a registry (``REGISTRY_COLUMNS``), one rule for every company: cash (tender offer or merger in cash) at the price
  paid (``opa_cash_exit``); share exchange at the documented ratio times the acquirer's value at the window exit, with the acquirer's
  distributions (``delisting_exchange``); no documented value (bankruptcy, liquidation, cancellation without an offer) at the last trade,
  marked, with the delisting scenario of the base (``delisting_last_trade``); no document: the window stays NA with the cause (``suspend``).
"""
import polars as pl

from marketdata.utils.identifiers import b3_symbol_expr

KEY = ["company_id", "formation_date"]
AGREE = 0.01
CASH_LIMIT = 0.05
BAR_COLUMNS = ["provider_symbol", "date", "close", "adjusted_close", "adjustment_segment", "break_reason", "volume", "cash_per_share"]
CORRECTION_COLUMNS = ["company_id", "formation_date", "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume",
                      "exit_volume", "entry_segment", "exit_segment", "return", "evidence", "correction_type"]
KEPT_COLUMNS = ["company_id", "formation_date", "provider_symbol", "b3_symbol", "entry", "exit", "return_yahoo_adj", "return_b3", "motivo",
                "situacao_b3"]
REASONS = ("divergencia_maior_1pp", "provento_maior_5pct")
B3_STATES = ("sem_serie_b3", "sem_extremo_b3", "sem_volume_b3", "quebra_b3")


def _window_bars(w, bars):
    """B3 bars of each window: the entry bar and every bar in (entry, exit], with the cash share of the previous close."""
    b = (bars.select(BAR_COLUMNS).sort("provider_symbol", "date")
         .with_columns((pl.col("cash_per_share").fill_null(0.0) / pl.col("close").shift(1).over("provider_symbol")).alias("cash_share"))
         .rename({"provider_symbol": "b3_symbol"}))
    return (w.select(KEY + ["b3_symbol", "entry", "exit"]).join(b, on="b3_symbol", how="inner")
            .filter((pl.col("date") >= pl.col("entry")) & (pl.col("date") <= pl.col("exit"))))


def b3_window_corrections(windows, bars, agree=AGREE, cash_limit=CASH_LIMIT):
    """``windows``: KEY, provider_symbol, entry, exit, return_yahoo_adj and optional correction_type (``return_crosscheck.windows``); only
    uncorrected Yahoo windows (``.SA``) are read. ``bars``: B3 total-return series (``BAR_COLUMNS``). Returns (corrections, kept): the
    ``b3_series`` corrections of the windows the rule moves to the B3, and the windows the rule would move but the B3 series cannot price
    (``situacao_b3``: no series, no bar at an end, no B3 volume at an end, or a break or a second segment in the window)."""
    w = windows
    if "correction_type" in w.columns:
        w = w.filter(pl.col("correction_type").is_null())
    w = (w.filter(pl.col("provider_symbol").str.ends_with(".SA") & pl.col("return_yahoo_adj").is_not_null())
         .select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]).with_columns(b3_symbol_expr().alias("b3_symbol")))
    if w.select(KEY).is_duplicated().any():
        raise ValueError("Janela repetida para a mesma companhia e data")
    inside = _window_bars(w, bars)
    ends = inside.filter((pl.col("date") == pl.col("entry")) | (pl.col("date") == pl.col("exit")))
    entry = ends.filter(pl.col("date") == pl.col("entry")).select(KEY + [pl.col(c).alias("entry_" + n) for c, n in
                                                                       [("adjusted_close", "adjusted"), ("volume", "volume"), ("adjustment_segment", "segment")]])
    exit_ = ends.filter(pl.col("date") == pl.col("exit")).select(KEY + [pl.col(c).alias("exit_" + n) for c, n in
                                                                       [("adjusted_close", "adjusted"), ("volume", "volume"), ("adjustment_segment", "segment")]])
    span = (inside.group_by(KEY).agg(pl.col("break_reason").filter(pl.col("date") > pl.col("entry")).drop_nulls().len().alias("_breaks"),
                                     pl.col("adjustment_segment").n_unique().alias("_segments"),
                                     pl.col("cash_share").filter(pl.col("date") > pl.col("entry")).max().alias("_cash_max")))
    has_series = w.select("b3_symbol").unique().join(bars.select(pl.col("provider_symbol").alias("b3_symbol")).unique(), on="b3_symbol", how="semi")
    r = (w.join(entry, on=KEY, how="left").join(exit_, on=KEY, how="left").join(span, on=KEY, how="left")
         .with_columns(pl.col("b3_symbol").is_in(has_series["b3_symbol"].implode()).alias("_series"),
                       (pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1).alias("return_b3")))
    diverges = ((pl.col("return_b3") - pl.col("return_yahoo_adj")).abs() > agree).fill_null(False)
    big_cash = (pl.col("_cash_max") > cash_limit).fill_null(False)
    r = r.with_columns(pl.concat_str([pl.when(diverges).then(pl.lit(REASONS[0])), pl.when(big_cash).then(pl.lit(REASONS[1]))],
                                     separator="+", ignore_nulls=True).alias("motivo"),
                       pl.when(~pl.col("_series")).then(pl.lit(B3_STATES[0]))
                       .when(pl.col("entry_adjusted").is_null() | pl.col("exit_adjusted").is_null()).then(pl.lit(B3_STATES[1]))
                       .when(~((pl.col("entry_volume") > 0) & (pl.col("exit_volume") > 0)).fill_null(True)).then(pl.lit(B3_STATES[2]))
                       .when((pl.col("_breaks") > 0) | (pl.col("_segments") > 1) | (pl.col("entry_segment") != pl.col("exit_segment")))
                       .then(pl.lit(B3_STATES[3])).alias("situacao_b3"))
    # Without a B3 return, divergence cannot be measured: such a window is listed only when a known large cash event is in it.
    r = r.filter(pl.col("motivo") != "")
    moved = r.filter(pl.col("situacao_b3").is_null())
    evidence = pl.format("Regra B3/B4 de 08/12/2026 (PENDENCIAS 0q): {}; série B3 {} completa na janela; Yahoo {} B3 {}", pl.col("motivo"),
                         pl.col("b3_symbol"), pl.col("return_yahoo_adj").round(6).cast(pl.String), pl.col("return_b3").round(6).cast(pl.String))
    corrections = moved.with_columns(pl.col("return_b3").alias("return"), evidence.alias("evidence"), pl.lit("b3_series").alias("correction_type"))
    kept = r.filter(pl.col("situacao_b3").is_not_null())
    return corrections.select(CORRECTION_COLUMNS).sort(KEY), kept.select(KEPT_COLUMNS).sort(KEY)


REGISTRY_COLUMNS = ["company_id", "formation_date", "simbolo_b3", "tipo", "valor_dinheiro", "relacao_troca", "simbolo_incorporadora", "documento",
                    "sha256", "publicado_em"]
EXIT_KINDS = {"dinheiro": "opa_cash_exit", "troca": "delisting_exchange", "sem_valor": "delisting_last_trade", "sem_documento": "suspend"}


def _bar(bars, symbol, day):
    row = bars.filter((pl.col("provider_symbol") == symbol) & (pl.col("date") == day))
    return row.row(0, named=True) if row.height else None


def delisting_corrections(registry, windows, bars):
    """Corrections of the delisting windows listed in ``registry`` (``REGISTRY_COLUMNS``; ``tipo`` in ``EXIT_KINDS``). ``windows``: KEY, provider_symbol,
    entry, exit of the formation returns (the 3-month rows, with or without a return); ``bars``: B3 total-return series of the delisted shares and of the
    acquirers (``BAR_COLUMNS``). The delisted share's last session ``d`` is its last bar up to the window exit. Values on the scale of the raw
    close at ``d``: entry = adjusted entry × close(d) / adjusted(d), so the delisted share's own distributions up to ``d`` count; exit = the cash
    paid, the ratio × the acquirer's close at ``d`` × its total return from ``d`` to the exit, or the close at ``d``. Refuses a row without its
    window, a document (except ``sem_documento``), an entry bar with B3 volume, one adjustment segment from entry to ``d`` (and, for an exchange,
    of the acquirer from ``d`` to the exit) or a positive value."""
    r = registry.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    missing = [c for c in REGISTRY_COLUMNS if c not in r.columns]
    if missing:
        raise ValueError("Registro de deslistagem sem as colunas: " + ", ".join(missing))
    unknown = set(r["tipo"].unique().to_list()) - set(EXIT_KINDS)
    if unknown:
        raise ValueError(f"Tipo de saída desconhecido: {sorted(map(str, unknown))}")
    if r.select(KEY).is_duplicated().any():
        raise ValueError("Saída repetida para a mesma companhia e data")
    if "horizon_months" in windows.columns:
        windows = windows.filter(pl.col("horizon_months") == 3)
    w = windows.select(KEY + ["provider_symbol", "entry", "exit"]).unique()
    rows = r.join(w, on=KEY, how="left")
    out = []
    for x in rows.iter_rows(named=True):
        key = (x["company_id"], x["formation_date"])
        if x["entry"] is None:
            raise ValueError(f"Saída sem janela na formação: {key}")
        kind = EXIT_KINDS[x["tipo"]]
        doc = f"documento {x['documento']}, publicado em {x['publicado_em']}, sha256 {str(x['sha256'])[:12]}"
        base = dict(company_id=x["company_id"], formation_date=x["formation_date"], provider_symbol=x["provider_symbol"], entry=x["entry"],
                    exit=x["exit"], correction_type=kind)
        if kind == "suspend":
            out.append({**base, "evidence": f"Regra B1 de 08/12/2026 (PENDENCIAS 0q): saída da bolsa sem documento do valor recebido; NA com causa"})
            continue
        if not all(str(x[c] or "").strip() for c in ["documento", "sha256", "publicado_em"]):
            raise ValueError(f"Saída sem documento: {key}")
        t = bars.filter((pl.col("provider_symbol") == x["simbolo_b3"]) & (pl.col("date") >= x["entry"]) & (pl.col("date") <= x["exit"])).sort("date")
        first = _bar(t, x["simbolo_b3"], x["entry"])
        if first is None or not (first["volume"] or 0) > 0:
            raise ValueError(f"Saída sem pregão com volume B3 na entrada: {key}")
        last = t.row(-1, named=True)
        if t["adjustment_segment"].n_unique() > 1 or t.filter(pl.col("date") > x["entry"])["break_reason"].drop_nulls().len():
            raise ValueError(f"Série da companhia que sai quebra entre a entrada e o último pregão: {key}")
        entry_value = first["adjusted_close"] * last["close"] / last["adjusted_close"]
        exit_volume, text = None, ""
        if kind == "opa_cash_exit":
            exit_value = float(x["valor_dinheiro"])
            text = f"saída em dinheiro a {exit_value:g} por ação"
        elif kind == "delisting_last_trade":
            exit_value = last["close"]
            text = f"saída sem valor documentado; último negócio em {last['date']} a {exit_value:g}, marcado (cenário de deslistagem)"
        else:
            acq = x["simbolo_incorporadora"]
            a = bars.filter((pl.col("provider_symbol") == acq) & (pl.col("date") >= last["date"]) & (pl.col("date") <= x["exit"])).sort("date")
            start, end = _bar(a, acq, last["date"]), _bar(a, acq, x["exit"])
            if start is None or end is None:
                raise ValueError(f"Incorporadora sem pregão no último dia da companhia ou na saída da janela: {key}")
            if a["adjustment_segment"].n_unique() > 1 or a.filter(pl.col("date") > last["date"])["break_reason"].drop_nulls().len():
                raise ValueError(f"Série da incorporadora quebra entre a troca e a saída da janela: {key}")
            ratio = float(x["relacao_troca"])
            exit_value = ratio * start["close"] * end["adjusted_close"] / start["adjusted_close"]
            exit_volume = end["volume"]
            text = f"troca por {ratio:g} ação(ões) de {acq} por ação, avaliadas na saída da janela com os proventos da incorporadora"
        if not (entry_value > 0 and exit_value > 0):
            raise ValueError(f"Valor de saída ou de entrada não positivo: {key}")
        out.append({**base, "entry_adjusted": entry_value, "exit_adjusted": exit_value, "entry_volume": first["volume"], "exit_volume": exit_volume,
                    "return": exit_value / entry_value - 1,
                    "evidence": f"Regra B1 de 08/12/2026 (PENDENCIAS 0q): {text}; {doc}"})
    schema = {"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "entry": pl.Date, "exit": pl.Date,
              "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Float64, "exit_volume": pl.Float64, "return": pl.Float64,
              "evidence": pl.String, "correction_type": pl.String}
    return pl.DataFrame(out, schema=schema).sort(KEY)
