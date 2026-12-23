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
  Decisions of 13/12/2026 (E1, the registry of the 65 windows): the cash part of a mixed exchange is added to the shares; a share received
  that only trades after the last session is valued at its first session, following a code change of the acquirer through the series
  lineage; an exit whose default is an asset without a B3 quote takes the documented cash alternative (``dinheiro_alternativo``); an
  exchange for two assets reads both. An asset received that trades only on another exchange is valued at its close there at the window
  exit and the rate of that day, with the source recorded (C1); only an asset without any price takes the documented cash alternative. The registry is ``versionado/live/deslistagem/registro_deslistagem.csv``.
"""
from datetime import date, timedelta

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


def b3_window_states(w, bars):
    """Every window of ``w`` (KEY, provider_symbol, entry, exit, return_yahoo_adj) measured on the B3 series of its symbol: ``b3_symbol``, ``return_b3``,
    ``_cash_max`` (largest cash event over the previous close) and ``situacao_b3`` (null when the B3 series prices the window)."""
    w = w.with_columns(pl.coalesce(b3_symbol_expr(), "provider_symbol").alias("b3_symbol"))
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
    return r.with_columns(pl.when(~pl.col("_series")).then(pl.lit(B3_STATES[0]))
                          .when(pl.col("entry_adjusted").is_null() | pl.col("exit_adjusted").is_null()).then(pl.lit(B3_STATES[1]))
                          .when(~((pl.col("entry_volume") > 0) & (pl.col("exit_volume") > 0)).fill_null(True)).then(pl.lit(B3_STATES[2]))
                          .when((pl.col("_breaks") > 0) | (pl.col("_segments") > 1) | (pl.col("entry_segment") != pl.col("exit_segment")))
                          .then(pl.lit(B3_STATES[3])).alias("situacao_b3"))


def b3_window_corrections(windows, bars, agree=AGREE, cash_limit=CASH_LIMIT):
    """``windows``: KEY, provider_symbol, entry, exit, return_yahoo_adj and optional correction_type (``return_crosscheck.windows``); only
    uncorrected Yahoo windows (``.SA``) are read. ``bars``: B3 total-return series (``BAR_COLUMNS``). Returns (corrections, kept): the
    ``b3_series`` corrections of the windows the rule moves to the B3, and the windows the rule would move but the B3 series cannot price
    (``situacao_b3``: no series, no bar at an end, no B3 volume at an end, or a break or a second segment in the window)."""
    w = windows
    if "correction_type" in w.columns:
        w = w.filter(pl.col("correction_type").is_null())
    w = (w.filter(pl.col("provider_symbol").str.ends_with(".SA") & pl.col("return_yahoo_adj").is_not_null())
         .select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]))
    r = b3_window_states(w, bars)
    diverges = ((pl.col("return_b3") - pl.col("return_yahoo_adj")).abs() > agree).fill_null(False)
    big_cash = (pl.col("_cash_max") > cash_limit).fill_null(False)
    r = r.with_columns(pl.concat_str([pl.when(diverges).then(pl.lit(REASONS[0])), pl.when(big_cash).then(pl.lit(REASONS[1]))],
                                     separator="+", ignore_nulls=True).alias("motivo"))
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
# Optional columns (decisions of 13/12/2026, E1): a second asset of an exchange and the currency of a cash value. Absent means empty.
OPTIONAL_COLUMNS = ["relacao_troca_2", "simbolo_incorporadora_2", "moeda", "cambio_brl", "cambio_documento"] + [
    # an asset received that trades only on another exchange (decision C1 of 13/12/2026): its close there at the window exit
    "relacao_externo", "ativo_externo", "preco_externo", "moeda_externo", "cambio_externo", "data_externo", "fonte_externo"] + [
    "ressalva"]  # what the documented value does not prove (23/12/2026); it goes to the evidence
EXTERNAL_LAG_DAYS = 7  # the foreign close is the last one on or before the window exit, at most this many days before it
EXIT_KINDS = {"dinheiro": "opa_cash_exit", "dinheiro_alternativo": "opa_cash_exit", "troca": "delisting_exchange",
              "sem_valor": "delisting_last_trade", "sem_documento": "suspend"}
REGISTRY = "versionado/live/deslistagem/registro_deslistagem.csv"
RULE = "Regra B1 de 08/12/2026 com as decisões E1 de 13/12/2026 (PENDENCIAS 0q)"


def _bar(bars, symbol, day):
    row = bars.filter((pl.col("provider_symbol") == symbol) & (pl.col("date") == day))
    return row.row(0, named=True) if row.height else None


def _number(value):
    text = str(value if value is not None else "").strip()
    return float(text) if text else None


def _cash(x, key):
    """The cash part in reais (``valor_dinheiro``; zero when empty) and its text. A value in another currency (``moeda``) needs the rate
    in reais (``cambio_brl``) and the document of the rate (``cambio_documento``)."""
    value = _number(x["valor_dinheiro"])
    if value is None:
        return 0.0, ""
    if value < 0:
        raise ValueError(f"Valor em dinheiro negativo: {key}")
    currency = str(x.get("moeda") or "BRL").strip().upper()
    if currency == "BRL":
        return value, f"R$ {value:g}"
    rate, source = _number(x.get("cambio_brl")), str(x.get("cambio_documento") or "").strip()
    if not (rate and rate > 0 and source):
        raise ValueError(f"Valor em {currency} sem câmbio documentado: {key}")
    return value * rate, f"{currency} {value:g} a R$ {rate:g} ({source})"


def _acquirer(bars, symbol, last_day, exit_day, key):
    """The B3 series of an asset received in an exchange, its first session on or after ``last_day`` and its bar at ``exit_day``
    (decision 2 of 13/12/2026, E1: a share that only starts trading after the delisted share's last session is valued at its first
    session; a code change of the asset inside the window is followed through the series lineage). The series is the one named ``symbol``
    or, when the bars carry ``source_ticker``, a lineage holding a bar of that ticker in [``last_day``, ``exit_day``]; exactly one of them
    must have a bar at ``exit_day``. The first session must be of the named ticker (when ``source_ticker`` is known)."""
    ticker = symbol.split(".")[0]
    names = set(bars.filter(pl.col("provider_symbol") == symbol)["provider_symbol"].unique().to_list())
    if "source_ticker" in bars.columns:
        names |= set(bars.filter((pl.col("source_ticker") == ticker) & (pl.col("date") >= last_day) & (pl.col("date") <= exit_day))
                     ["provider_symbol"].unique().to_list())
    reach = sorted(n for n in names if _bar(bars, n, exit_day) is not None)
    if len(reach) != 1:
        state = "nenhuma série" if not reach else "mais de uma série (" + ", ".join(reach) + ")"
        raise ValueError(f"Ativo recebido {symbol}: {state} com pregão na saída da janela: {key}")
    a = bars.filter((pl.col("provider_symbol") == reach[0]) & (pl.col("date") >= last_day) & (pl.col("date") <= exit_day)).sort("date")
    start, end = a.row(0, named=True), _bar(a, reach[0], exit_day)
    if "source_ticker" in a.columns and start.get("source_ticker") not in (None, ticker):
        raise ValueError(f"Primeiro pregão do ativo recebido {symbol} em outro código ({start['source_ticker']}): {key}")
    if a["adjustment_segment"].n_unique() > 1 or a.filter(pl.col("date") > start["date"])["break_reason"].drop_nulls().len():
        raise ValueError(f"Série do ativo recebido {symbol} quebra entre a troca e a saída da janela: {key}")
    return reach[0], start, end


def _load(registry):
    r = registry.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    missing = [c for c in REGISTRY_COLUMNS if c not in r.columns]
    if missing:
        raise ValueError("Registro de deslistagem sem as colunas: " + ", ".join(missing))
    r = r.with_columns([pl.lit(None, pl.String).alias(c) for c in OPTIONAL_COLUMNS if c not in r.columns])
    unknown = set(r["tipo"].unique().to_list()) - set(EXIT_KINDS)
    if unknown:
        raise ValueError(f"Tipo de saída desconhecido: {sorted(map(str, unknown))}")
    if r.select(KEY).is_duplicated().any():
        raise ValueError("Saída repetida para a mesma companhia e data")
    return r


def _external(x, exit_day, key):
    """Value in reais of the asset received on another exchange (``ativo_externo``), or (0, "") when none: ratio × its close at the
    window exit (``data_externo``, the last foreign session on or before the exit) × the rate in reais of that day, with the source of
    both (``fonte_externo``). Its distributions inside the window are not counted."""
    ratio, asset = _number(x.get("relacao_externo")), str(x.get("ativo_externo") or "").strip()
    if ratio is None and not asset:
        return 0.0, ""
    price, currency = _number(x.get("preco_externo")), str(x.get("moeda_externo") or "").strip().upper()
    rate = 1.0 if currency == "BRL" else _number(x.get("cambio_externo"))
    day, source = str(x.get("data_externo") or "").strip()[:10], str(x.get("fonte_externo") or "").strip()
    if not (ratio and ratio > 0 and asset and price and price > 0 and currency and rate and rate > 0 and day and source):
        raise ValueError(f"Ativo recebido em outra bolsa sem relação, preço, moeda, câmbio, data ou fonte: {key}")
    if exit_day is not None:
        when = date.fromisoformat(day)
        if not (exit_day - timedelta(days=EXTERNAL_LAG_DAYS) <= when <= exit_day):
            raise ValueError(f"Cotação de fora em {day}, fora da semana que termina na saída da janela ({exit_day}): {key}")
    fx = "" if currency == "BRL" else f" a R$ {rate:g}"
    return ratio * price * rate, f"{ratio:g} de {asset} a {currency} {price:g}{fx} em {day} ({source})"


def _row_problem(x):
    """What a registry row lacks before it can be priced, or None (the checks that need no price)."""
    if x["tipo"] == "sem_documento":
        return None
    if not all(str(x[c] or "").strip() for c in ["documento", "sha256", "publicado_em"]):
        return "Saída sem documento"
    if x["tipo"] == "sem_valor":
        return None
    try:
        _cash(x, None)
    except ValueError as e:
        return str(e).rsplit(":", 1)[0]
    if x["tipo"] != "troca":
        return None if _number(x["valor_dinheiro"]) is not None else "Saída em dinheiro sem valor"
    try:
        external, _ = _external(x, None, None)
    except ValueError as e:
        return str(e).rsplit(":", 1)[0]
    assets = [(x["relacao_troca"], x["simbolo_incorporadora"]), (x["relacao_troca_2"], x["simbolo_incorporadora_2"])]
    if any((_number(q) is None) != (not str(s or "").strip()) for q, s in assets):
        return "Ativo recebido sem relação de troca ou sem símbolo"
    ratios = [_number(q) for q, _ in assets if _number(q) is not None]
    if not ratios and not external:
        return "Troca sem ativo recebido"
    if not all(q > 0 for q in ratios):
        return "Relação de troca não positiva"
    return None


def registry_pending(registry):
    """Rows of the registry that the rule would refuse before looking at a price (document, cash value, currency rate, asset received),
    with the reason (``pendencia``); empty when the registry is complete."""
    r = _load(registry)
    rows = [{**{k: x[k] for k in KEY + ["simbolo_b3", "tipo"]}, "pendencia": p} for x in r.iter_rows(named=True) if (p := _row_problem(x))]
    return pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "simbolo_b3": pl.String, "tipo": pl.String,
                                      "pendencia": pl.String})


def delisting_corrections(registry, windows, bars):
    """Corrections of the delisting windows listed in ``registry`` (``REGISTRY_COLUMNS``, optional ``OPTIONAL_COLUMNS``; ``tipo`` in
    ``EXIT_KINDS``). ``windows``: KEY, provider_symbol, entry, exit of the formation returns (the 3-month rows, with or without a return);
    ``bars``: B3 total-return series of the delisted shares and of the assets received (``BAR_COLUMNS``, optional ``source_ticker``).

    The delisted share's last session ``d`` is its last bar up to the window exit. Values on the scale of the raw close at ``d``:
    entry = adjusted entry × close(d) / adjusted(d), so the delisted share's own distributions up to ``d`` count. Exit, one rule for every
    company (B1 of 08/12/2026 and the decisions of 13/12/2026, E1):
    - ``dinheiro``: the cash paid. ``dinheiro_alternativo``: the documented cash alternative the shareholder could choose, for an exit whose
      default is an asset without a B3 quote (decision 3). A value in another currency at the documented rate in reais.
    - ``troca``: for each asset received (``simbolo_incorporadora`` and, when given, ``simbolo_incorporadora_2``; decision 4), the ratio ×
      the asset's close at its first session on or after ``d`` × its total return from that session to the exit (decision 2), plus the cash
      part of a mixed exchange (``valor_dinheiro``, decision 1), held to the exit without interest, plus an asset quoted only on another
      exchange (``ativo_externo``; C1 of 13/12/2026) at its close there at the window exit × the rate in reais. An exchange in which
      nothing received trades on the B3 is an ``opa_cash_exit`` (documented values, B3 volume at entry only).
    - ``sem_valor``: the close at ``d``, marked (delisting scenario of the base). ``sem_documento``: NA with the cause (``suspend``).
    The rule stops at the first row it refuses (one refused row refuses the whole registry): a registry enters a run only after
    ``registry_pending`` is empty and the measurement prices every row. Refuses a row whose share still trades at the window exit, a row
    without its window, a document (except ``sem_documento``), an entry bar with B3 volume, one adjustment segment from
    entry to ``d`` (and, for each asset received, from its first session to the exit) or a positive value; a ``troca`` without an asset;
    an asset with a ratio and no symbol or the reverse."""
    r = _load(registry)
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
            out.append({**base, "evidence": f"{RULE}: saída da bolsa sem documento do valor recebido; NA com causa"})
            continue
        problem = _row_problem(x)
        if problem:
            raise ValueError(f"{problem}: {key}")
        t = bars.filter((pl.col("provider_symbol") == x["simbolo_b3"]) & (pl.col("date") >= x["entry"]) & (pl.col("date") <= x["exit"])).sort("date")
        first = _bar(t, x["simbolo_b3"], x["entry"])
        if first is None or not (first["volume"] or 0) > 0:
            raise ValueError(f"Saída sem pregão com volume B3 na entrada: {key}")
        last = t.row(-1, named=True)
        if last["date"] >= x["exit"]:
            raise ValueError(f"Companhia ainda negocia na saída da janela: {key}")
        if t["adjustment_segment"].n_unique() > 1 or t.filter(pl.col("date") > x["entry"])["break_reason"].drop_nulls().len():
            raise ValueError(f"Série da companhia que sai quebra entre a entrada e o último pregão: {key}")
        entry_value = first["adjusted_close"] * last["close"] / last["adjusted_close"]
        exit_volume, text = None, ""
        if kind == "opa_cash_exit":
            exit_value, cash_text = _cash(x, key)
            if x["tipo"] == "dinheiro_alternativo":
                text = f"padrão em ativo sem cotação na B3; alternativa documentada em dinheiro de {cash_text} por ação"
            else:
                text = f"saída em dinheiro a {cash_text} por ação"
        elif kind == "delisting_last_trade":
            exit_value = last["close"]
            text = f"saída sem valor documentado; último negócio em {last['date']} a {exit_value:g}, marcado (cenário de deslistagem)"
        else:
            assets = [(_number(q), str(s).strip()) for q, s in [(x["relacao_troca"], x["simbolo_incorporadora"]),
                                                                 (x["relacao_troca_2"], x["simbolo_incorporadora_2"])] if _number(q) is not None]
            exit_value, cash_text = _cash(x, key)
            external, external_text = _external(x, x["exit"], key)
            exit_value += external
            parts = []
            for i, (ratio, symbol) in enumerate(assets):
                series, start, end = _acquirer(bars, symbol, last["date"], x["exit"], key)
                exit_value += ratio * start["close"] * end["adjusted_close"] / start["adjusted_close"]
                if i == 0:
                    exit_volume = end["volume"]
                parts.append(f"{ratio:g} de {symbol}" + (f" (série {series})" if series != symbol else "")
                             + ("" if start["date"] == last["date"] else " a partir do primeiro pregão")
                             + f", em {start['date']} com volume {start['volume']:g}")
            if not assets:
                kind = base["correction_type"] = "opa_cash_exit"  # nothing received trades on the B3: documented values only, as a cash exit
            parts += [external_text] if external_text else []
            text = ("troca por " + " e ".join(parts) + (f", mais {cash_text} em dinheiro" if cash_text else "")
                    + (" por ação, avaliada na saída da janela com os proventos dos ativos recebidos na B3" if assets
                       else " por ação, valores documentados mantidos até a saída da janela"))
        if not (entry_value > 0 and exit_value > 0):
            raise ValueError(f"Valor de saída ou de entrada não positivo: {key}")
        out.append({**base, "entry_adjusted": entry_value, "exit_adjusted": exit_value, "entry_volume": first["volume"], "exit_volume": exit_volume,
                    "return": exit_value / entry_value - 1, "evidence": f"{RULE}: {text}; {doc}" + (f"; ressalva: {note}" if (note := str(x["ressalva"] or "").strip()) else "")})
    schema = {"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "entry": pl.Date, "exit": pl.Date,
              "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Float64, "exit_volume": pl.Float64, "return": pl.Float64,
              "evidence": pl.String, "correction_type": pl.String}
    return pl.DataFrame(out, schema=schema).sort(KEY)
