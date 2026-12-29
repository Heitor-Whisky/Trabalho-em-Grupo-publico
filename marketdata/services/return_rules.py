"""Rules that pick the price source of a formation window (decisions of 08/12/2026, second stress battery, PENDENCIAS 0q).

Pure functions: frames in, frames out. Their output rows are ``inputs.return_corrections`` of the formation
(``formation_panel.apply_return_corrections``), so the formation code does not change; a run applies a rule by building its
corrections with these functions and passing the table in its configuration.

- ``b3_window_corrections`` (B3 and B4): a provider (Yahoo) window takes the B3 total return when the B3 series is complete over
  the window (both ends with an adjusted close and B3 volume, one adjustment segment, no break inside), whatever the difference
  between the two (decision of 24/12/2026, "B3 sempre que a série for completa", which drops the 1 p.p. floor of decision B3 of
  08/12/2026). The B3 series must be built with ``cash_formula="canonical"`` (decision B4: the provider's ex-day formula reinvests the
  cash). The evidence says whether the sources differ by more than ``AGREE`` (1 p.p.) or a B3 cash event passes ``CASH_LIMIT`` of the
  previous close. Where the B3 series is not complete the window stays on the provider; when one of those two reasons is known in it, it
  is listed (``kept``) and marked in the base through ``row_flags``.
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
TYPED_SCHEMA = {"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "entry": pl.Date, "exit": pl.Date,
                "entry_adjusted": pl.Float64, "exit_adjusted": pl.Float64, "entry_volume": pl.Float64, "exit_volume": pl.Float64, "return": pl.Float64,
                "evidence": pl.String, "correction_type": pl.String}
KEPT_COLUMNS = ["company_id", "formation_date", "provider_symbol", "b3_symbol", "entry", "exit", "return_yahoo_adj", "return_b3", "motivo",
                "situacao_b3"]
REASONS = ("divergencia_maior_1pp", "provento_maior_5pct")
COMPLETE = "serie_b3_completa"  # the reason of a window with neither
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
    ``b3_series`` corrections of every window the B3 series prices, and the windows it cannot price that hold a known reason to distrust
    the provider (``situacao_b3``: no series, no bar at an end, no B3 volume at an end, or a break or a second segment in the window)."""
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
    kept = r.filter(pl.col("situacao_b3").is_not_null() & (pl.col("motivo") != ""))
    moved = r.filter(pl.col("situacao_b3").is_null()).with_columns(pl.col("motivo").replace("", COMPLETE))
    evidence = pl.format("B3 sempre que a série for completa, decisão de dez/2026 (PENDENCIAS 0q): {}; série B3 {} completa na janela; Yahoo {} B3 {}", pl.col("motivo"),
                         pl.col("b3_symbol"), pl.col("return_yahoo_adj").round(6).cast(pl.String), pl.col("return_b3").round(6).cast(pl.String))
    corrections = moved.with_columns(pl.col("return_b3").alias("return"), evidence.alias("evidence"), pl.lit("b3_series").alias("correction_type"))
    return corrections.select(CORRECTION_COLUMNS).sort(KEY), kept.select(KEPT_COLUMNS).sort(KEY)


REGISTRY_COLUMNS = ["company_id", "formation_date", "simbolo_b3", "tipo", "valor_dinheiro", "relacao_troca", "simbolo_incorporadora", "documento",
                    "sha256", "publicado_em"]
# Optional columns (decisions of 13/12/2026, E1): a second asset of an exchange and the currency of a cash value. Absent means empty.
OPTIONAL_COLUMNS = ["relacao_troca_2", "simbolo_incorporadora_2", "moeda", "cambio_brl", "cambio_documento"] + [
    # an asset received that trades only on another exchange (decision C1 of 13/12/2026): its close there at the window exit
    "relacao_externo", "ativo_externo", "preco_externo", "moeda_externo", "cambio_externo", "data_externo", "fonte_externo"] + [
    # a subscription right the first asset received distributes inside the window, valued as in E10 (ratio × its last close seen up to the exit)
    "direito_relacao", "direito_data_ex", "direito_preco", "direito_data_preco", "direito_fonte"] + [
    # the day from which the first asset received carries the holder's rights, when its document leaves out a distribution the old shares still get
    "ativo_desde", "ativo_desde_documento"] + [
    # a distribution of the share that leaves whose com date is its last session: it never trades ex, so the series has no bar for it. The value per share is
    # already inside ``valor_dinheiro``; the builder of the B3 series stops when the exchange registers one that is not declared here
    "provento_final", "provento_final_documento"] + [
    "ressalva"]  # what the documented value does not prove (23/12/2026); it goes to the evidence
RIGHT_BREAK = "spinoff_or_subscription"
SHARE_BREAKS = (RIGHT_BREAK, "recorded_event_without_ratio")  # shares of another company: marked by the letter C, or registered by B3 without a usable ratio
EXTERNAL_LAG_DAYS = 7  # the foreign close is the last one on or before the window exit, at most this many days before it
EXIT_KINDS = {"dinheiro": "opa_cash_exit", "dinheiro_alternativo": "opa_cash_exit", "troca": "delisting_exchange",
              "sem_valor": "delisting_last_trade", "sem_documento": "suspend"}
REGISTRY = "versionado/live/deslistagem/registro_deslistagem.csv"
# the month only: market_signals.event_dates would read a full date as an event of a window that is open in December 2026
RULE = "Regra B1 de dez/2026 com as decisões E1 do mesmo mês (PENDENCIAS 0q)"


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


def _acquirer(bars, symbol, own, last_day, exit_day, key, right=None):
    """The value at ``exit_day`` of one share of an asset received in an exchange, with its first session on or after ``last_day`` (decision 2 of
    13/12/2026, E1: a share that only starts trading after the delisted share's last session is valued at its first session; a code change of the
    asset inside the window is followed through the series lineage). Returns (series, first bar, exit bar, value).

    The series is the one named ``symbol`` when it has a bar at ``exit_day``; without it, and with ``source_ticker`` in the bars, the only lineage that
    has one and holds a bar of that ticker in [``last_day``, ``exit_day``]. The first session must be of the named ticker (when ``source_ticker`` is
    known): the bars of ``own``, the delisted share, are skipped, because the lineage of a successor (ABEV3, RAIL3) starts in its predecessor.
    ``right`` (``_right``) explains one break: the ex day of a subscription right. The value is then the share's total return without the right,
    chained over that day at (close + cash) / previous close, plus the right of the shares held at its last close seen (E10). Any other break stops."""
    ticker = symbol.split(".")[0]
    names = [symbol] if _bar(bars, symbol, exit_day) is not None else []
    if not names and "source_ticker" in bars.columns:
        names = [n for n in bars.filter((pl.col("source_ticker") == ticker) & (pl.col("date") >= last_day) & (pl.col("date") <= exit_day))
                 ["provider_symbol"].unique().sort().to_list() if _bar(bars, n, exit_day) is not None]
    if len(names) != 1:
        state = "nenhuma série" if not names else "mais de uma série (" + ", ".join(names) + ")"
        raise ValueError(f"Ativo recebido {symbol}: {state} com pregão na saída da janela: {key}")
    a = bars.filter((pl.col("provider_symbol") == names[0]) & (pl.col("date") >= last_day) & (pl.col("date") <= exit_day)).sort("date")
    if "source_ticker" in a.columns and own != symbol:
        a = a.filter(~(pl.col("source_ticker") == own.split(".")[0]).fill_null(False))
        if a.height and a["source_ticker"][0] not in (None, ticker):
            raise ValueError(f"Primeiro pregão do ativo recebido {symbol} em outro código ({a['source_ticker'][0]}): {key}")
    if not a.height:
        raise ValueError(f"Ativo recebido {symbol} sem pregão até a saída da janela: {key}")
    return names[0], a.row(0, named=True), a.row(-1, named=True), _held(a, right, f"ativo recebido {symbol}", exit_day, key)


def _held(a, right, asset, exit_day, key):
    """The value, at the last bar of ``a``, of one share held from its first bar, on the scale of the raw close of that first bar. ``right`` explains one
    break, the ex day of a subscription right (see ``_acquirer``) or, with ``breaks``, of the shares of another company; any other break stops."""
    start, end = a.row(0, named=True), a.row(-1, named=True)
    before, after = a, a.head(0)
    if right:
        ex = a.filter(pl.col("date") == right["ex"])
        # B3 may leave out the letter of the ex day and only change the distribution number (RAIZ55 on 09/11/2026): with the document, that marks it too
        unmarked = ex.height and right.get("renumbered") and ex["break_reason"][0] is None and "distribution_changed" in a.columns and ex["distribution_changed"][0]
        # a dividend or a split recorded on the day explains the new number by itself: it proves no right
        unmarked = unmarked and not (ex["cash_per_share"][0] or 0) > 0 and ("share_ratio" not in a.columns or (ex["share_ratio"][0] or 1.0) == 1.0)
        if not ex.height or right["ex"] <= start["date"] or right["seen"] > exit_day or not (unmarked or ex["break_reason"][0] in right.get("breaks", (RIGHT_BREAK,))):
            raise ValueError(f"Direito do {asset} sem quebra de subscrição ou de cisão na data ex {right['ex']}, ou com preço de depois da saída: {key}")
        before, after = a.filter(pl.col("date") < right["ex"]), a.filter(pl.col("date") >= right["ex"])
    if any(part.height and part["adjustment_segment"].n_unique() > 1 for part in (before, after)) or any(
            part.filter(pl.col("date") > part["date"].min())["break_reason"].drop_nulls().len() for part in (before, after) if part.height):
        raise ValueError(f"Série do {asset} quebra entre o primeiro pregão e a saída da janela: {key}")
    if not right:
        return start["close"] * end["adjusted_close"] / start["adjusted_close"]
    last, first = before.row(-1, named=True), after.row(0, named=True)
    held = start["close"] / start["adjusted_close"] * last["adjusted_close"]  # value of one share, distributions reinvested, on the eve
    return (held * (first["close"] + (first["cash_per_share"] or 0.0)) / last["close"] * end["adjusted_close"] / first["adjusted_close"]
            + held / last["close"] * right["ratio"] * right["price"])


def _right(x, key):
    """The subscription right the first asset received distributes inside the window (``direito_*``), or None: subscription ratio per share, ex day, last
    close seen up to the window exit with its day, and the documents. All or nothing."""
    ratio, price = _number(x.get("direito_relacao")), _number(x.get("direito_preco"))
    ex, seen, source = (str(x.get(c) or "").strip() for c in ("direito_data_ex", "direito_data_preco", "direito_fonte"))
    if ratio is None and price is None and not (ex or seen or source):
        return None
    if not (ratio and ratio > 0 and price and price > 0 and ex and seen >= ex and source and str(x["simbolo_incorporadora"] or "").strip()):
        raise ValueError(f"Direito do ativo recebido sem relação, preço, data ou documento: {key}")
    return {"ratio": ratio, "price": price, "ex": date.fromisoformat(ex), "seen": date.fromisoformat(seen), "source": source}


RIGHTS_COLUMNS = ["company_id", "formation_date", "simbolo_b3", "tipo", "decisao", "dia_ex", "novas_por_acao", "direito", "preco_do_direito", "preco_em", "documento",
                  "sha256", "motivo"]
RIGHTS_FACTOR = "fator_cotacao"  # optional: the quotation factor of the right (100: the price is of 100 rights); empty means 1
RIGHTS_DECISIONS = ("corrigir", "suspender")
RIGHTS_KINDS = {"direito": "Regra E10 dos direitos de subscrição, janelas acrescentadas em dez/2026",
                "acao": "Regra E02 das cisões, janelas acrescentadas em dez/2026"}  # the inherited rule of each kind
RIGHTS_TICK, RIGHTS_BAND, RIGHTS_DIFFERENCE = 0.01, 0.01, 0.01  # E10: lowest price, one tick of the right over the window return, difference that corrects


def rights_corrections(rights, windows, bars):
    """Corrections of the windows with a subscription right listed in ``rights`` (``RIGHTS_COLUMNS``), by the E10 rule of the inherited base
    (versionado/insumos/base/reconstrucoes_subscricoes_e10.csv). The B3 series breaks on the ex day of a right, so the window would stay on the provider,
    which either ignores the right or lowers every earlier price by a theoretical factor.
    - ``corrigir``: ``documental``; the exit is the share's own total return, chained over the ex day without the right, plus new shares per share × the
      right's last close seen up to the exit. It needs the document, B3 volume at both ends, no other break in the window, a right that measures something
      (at the lowest price of the exchange, one tick of it must be worth at most 1 point of return), and a return more than 1 point away from the provider's: a listed window that
      stops meeting the rule stops the step, it is not kept in silence.
    ``tipo`` ``acao``: the shareholder received shares of another company (a spin-off, or a distribution in kind), the E02 rule of the corrections
    v17 inherited: the same return, plus shares received per share × their close on the exit day, which must be the one
    of their own B3 series. The lowest price limit is of the rights only.
    A closed window without a provider return (the provider dropped the symbol: RAIZ4, which became RAIZ55 in November 2026) has nothing to differ from:
    the 1 point difference does not apply, and every other condition does.
    - ``suspender``: NA with the cause (``motivo``): the right closed at the lowest price and one tick of it is worth more than 1 point (whatever the provider
      did, and whether or not the series breaks on the ex day), or it has no price and the provider applied a theoretical factor.
    One row per right. A window with more than one (RAIZ55 in November 2026: common, class B preferred and units) adds them all: the rows must
    share the decision, the ex day, the document's window and the symbol, and one right without a price suspends the window (``suspender``), never half a sum.
    ``preco_do_direito`` is the price as quoted, for ``fator_cotacao`` rights; the lowest price, R$ 0.01 as quoted, is worth one factor-th of it per right.
    ``windows``: KEY, provider_symbol, entry, exit, return_yahoo_adj; ``bars``: as in ``delisting_corrections``, and optional ``distribution_changed``."""
    missing = [c for c in RIGHTS_COLUMNS if c not in rights.columns]
    if missing:
        raise ValueError("Tabela dos direitos de subscrição sem as colunas: " + ", ".join(missing))
    r = rights.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    if RIGHTS_FACTOR not in r.columns:
        r = r.with_columns(pl.lit(None, pl.String).alias(RIGHTS_FACTOR))
    r = r.with_columns(pl.col("direito").cast(pl.String).str.strip_chars())
    if r.select(KEY + ["direito"]).is_duplicated().any():
        raise ValueError("Direito de subscrição repetido para a mesma companhia e data")
    out = []
    joined = r.join(windows.select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]), on=KEY, how="left").sort(*KEY, "direito", nulls_last=True)
    for group in joined.partition_by(KEY, maintain_order=True):
        out.append(_righted(group.to_dicts(), bars))
    return pl.DataFrame(out, schema=TYPED_SCHEMA).sort(KEY)


def _righted(rows, bars):
    """The correction of one window from its rows of the table of rights (see ``rights_corrections``)."""
    x = rows[0]
    key = (x["company_id"], x["formation_date"])
    texts = [{c: str(y[c] or "").strip() for c in (*RIGHTS_COLUMNS, RIGHTS_FACTOR)} for y in rows]
    text = texts[0]
    if x["entry"] is None or x["exit"] is None:
        raise ValueError(f"Direito de subscrição sem janela fechada na formação: {key}")
    if any(t["decisao"] not in RIGHTS_DECISIONS or t["tipo"] not in RIGHTS_KINDS or not t["dia_ex"] or not t["documento"] or len(t["sha256"]) != 64 for t in texts):
        raise ValueError(f"Direito de subscrição sem tipo, decisão, dia ex, documento ou sha256: {key}")
    if len(rows) > 1 and (text["tipo"] != "direito" or any(len({t[c] for t in texts}) > 1 for c in ("tipo", "decisao", "dia_ex", "simbolo_b3"))):
        raise ValueError(f"Os direitos de uma janela têm de ter o mesmo tipo (direito), decisão, dia ex e símbolo: {key}")
    if text["simbolo_b3"].removesuffix(".B3") != x["provider_symbol"].rsplit(".", 1)[0]:
        raise ValueError(f"Direito de subscrição de outro símbolo ({text['simbolo_b3']}, a janela é de {x['provider_symbol']}): {key}")
    ex = date.fromisoformat(text["dia_ex"])
    if not x["entry"] < ex <= x["exit"]:
        raise ValueError(f"Dia ex do direito fora da janela: {key}")
    rule, shares = RIGHTS_KINDS[text["tipo"]], text["tipo"] == "acao"
    papers, notes = (list(dict.fromkeys(v)) for v in ((f"documento {t['documento']}, sha256 {t['sha256'][:12]}" for t in texts), (t["motivo"] for t in texts if t["motivo"])))
    doc = "; ".join(papers + notes)
    base = dict(company_id=x["company_id"], formation_date=x["formation_date"], provider_symbol=x["provider_symbol"], entry=x["entry"], exit=x["exit"])
    if text["decisao"] == "suspender":
        if not notes:
            raise ValueError(f"Janela suspensa sem motivo: {key}")
        return {**base, "correction_type": "suspend", "evidence": f"{rule}: direito ex em {ex} sem preço utilizável; NA com causa; {doc}"}
    parts = []
    for t in texts:
        ratio, quoted, factor = _number(t["novas_por_acao"]), _number(t["preco_do_direito"]), _number(t[RIGHTS_FACTOR]) if t[RIGHTS_FACTOR] else 1.0
        if not (ratio and ratio > 0 and quoted and quoted > 0 and t["direito"] and t["preco_em"] >= t["dia_ex"]):
            raise ValueError(f"Direito de subscrição sem relação, código, preço ou data do preço: {key}")
        if not factor or factor < 1 or factor != int(factor) or (shares and factor != 1):
            raise ValueError(f"Fator de cotação do direito inválido: {key}")
        parts.append((t["direito"], ratio, quoted, factor, date.fromisoformat(t["preco_em"])))
    a = bars.filter((pl.col("provider_symbol") == text["simbolo_b3"]) & (pl.col("date") >= x["entry"]) & (pl.col("date") <= x["exit"])).sort("date")
    first, last = (_bar(a, text["simbolo_b3"], d) for d in (x["entry"], x["exit"]))
    if first is None or last is None or not ((first["volume"] or 0) > 0 and (last["volume"] or 0) > 0):
        raise ValueError(f"Janela com direito sem pregão com volume B3 na entrada ou na saída: {key}")
    seen = max(p[4] for p in parts)
    if shares:
        got = _bar(bars, text["direito"] + ".B3", x["exit"])
        if seen != x["exit"] or got is None or not (got["volume"] or 0) > 0 or abs(got["close"] - parts[0][2]) > 1e-9:
            raise ValueError(f"Ação recebida sem o fechamento da própria série na saída da janela: {key}")
    # one right quoted per share keeps the order of the product, and the last digit, of the windows corrected before
    ratio, price = parts[0][1:3] if len(parts) == 1 and parts[0][3] == 1 else (1.0, sum(p[1] * p[2] / p[3] for p in parts))
    value = _held(a, {"ratio": ratio, "price": price, "ex": ex, "seen": seen, "breaks": SHARE_BREAKS if shares else (RIGHT_BREAK,), "renumbered": not shares},
                  f"papel {text['simbolo_b3']}", x["exit"], key)
    total, eve = value / first["close"] - 1, a.filter(pl.col("date") < ex)["close"][-1]
    # one tick of every right at the lowest price, over the share on the eve
    band = 0.0 if shares else sum(ratio * RIGHTS_TICK / factor for _, ratio, quoted, factor, _ in parts if quoted <= RIGHTS_TICK) / eve
    apart = None if x["return_yahoo_adj"] is None else total - x["return_yahoo_adj"]
    if band > RIGHTS_BAND or (apart is not None and abs(apart) <= RIGHTS_DIFFERENCE):
        raise ValueError(f"A regra não corrige esta janela (direito no preço mínimo com banda acima de 1 ponto, ou diferença de até 1 ponto): {key}, "
                         f"diferença de {'sem retorno do provedor' if apart is None else f'{100 * apart:.4f} ponto'} e um tique de {100 * band:.4f}")
    what = lambda code, ratio, quoted, factor, day: (f"{ratio:g} ação {'recebida' if shares else 'nova'} por ação, {code} a R$ {quoted:g}"
                                                     + (f" por {factor:g}" if factor != 1 else "") + f" em {day}")
    return {**base, "correction_type": "documental", "entry_adjusted": first["close"], "exit_adjusted": value, "entry_volume": first["volume"],
            "exit_volume": last["volume"], "return": total,
            "evidence": f"{rule}: {'ação recebida' if shares else 'direito'} ex em {ex}, {'; '.join(what(*p) for p in parts)}; "
                        f"série B3 {text['simbolo_b3']}; Yahoo {'sem retorno' if apart is None else format(x['return_yahoo_adj'], '.6f')}; {doc}"}


def rights_quotes(rights, windows, quotes):
    """The rows of ``rights`` that do not hold the last close of the right up to the window exit: the price, the day (``preco_em``) and the quotation factor
    are compared with ``quotes`` (the B3 spot file: ticker, date, close_raw, quote_factor), and no session of the right may come after that day and up to the
    exit of its window (``windows``: KEY, exit). Returns the rows with what the file has; empty when all agree."""
    day = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date()
    r = rights.filter((pl.col("decisao") == "corrigir") & (pl.col("tipo") == "direito")).with_columns(
        day("formation_date").alias("formation_date"), pl.col("direito").str.strip_chars(), pl.col("preco_do_direito").cast(pl.Float64).alias("_price"), day("preco_em").alias("_day"))
    r = r.with_columns((pl.col(RIGHTS_FACTOR).replace("", None).cast(pl.Float64) if RIGHTS_FACTOR in r.columns else pl.lit(None, pl.Float64)).fill_null(1.0).alias("_factor"))
    r = r.join(windows.select("company_id", day("formation_date").alias("formation_date"), "exit").unique(), on=KEY, how="left")
    q = quotes.select(pl.col("ticker").alias("direito"), day("date").alias("_seen"), "close_raw", "quote_factor")
    last = (r.select(*KEY, "direito", "exit").join(q, on="direito", how="inner").filter(pl.col("_seen") <= pl.col("exit")).sort("_seen")
            .group_by(*KEY, "direito").agg(pl.col("_seen", "close_raw", "quote_factor").last()))
    j = r.join(last, on=[*KEY, "direito"], how="left")
    good = (pl.col("_seen") == pl.col("_day")) & ((pl.col("close_raw") - pl.col("_price")).abs() < 1e-9) & (pl.col("quote_factor") == pl.col("_factor"))
    return j.filter(~good.fill_null(False)).select(*KEY, "direito", "preco_do_direito", "preco_em", pl.col("_factor").alias(RIGHTS_FACTOR), "exit",
                                                   pl.col("_seen").alias("ultimo_pregao"), "close_raw", "quote_factor").sort(*KEY, "direito")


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


def _since(x, last_day, key):
    """The day from which the first asset received is valued: the delisted share's last session or, when the documents say that the new shares do not get
    a distribution whose com date is that session, the later day they give (``ativo_desde``, with ``ativo_desde_documento``)."""
    since, source = str(x.get("ativo_desde") or "").strip(), str(x.get("ativo_desde_documento") or "").strip()
    if not since and not source:
        return last_day
    if not (since and source and str(x["simbolo_incorporadora"] or "").strip()) or (last_day and date.fromisoformat(since) <= last_day):
        raise ValueError(f"Ativo recebido com ativo_desde sem data, documento ou símbolo, ou até o último pregão: {key}")
    return date.fromisoformat(since)


def _row_problem(x):
    """What a registry row lacks before it can be priced, or None (the checks that need no price)."""
    if x["tipo"] == "sem_documento":
        return None
    if not all(str(x[c] or "").strip() for c in ["documento", "sha256", "publicado_em"]):
        return "Saída sem documento"
    final, source = _number(x.get("provento_final")), str(x.get("provento_final_documento") or "").strip()
    if (final is None) != (not source) or (final is not None and not 0 < final <= (_number(x["valor_dinheiro"]) or 0.0)):
        return "Provento do último pregão sem documento ou fora do valor em dinheiro"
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
    try:
        _right(x, None)
        _since(x, None, None)
    except ValueError as e:
        return str(e).rsplit(":", 1)[0]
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
    an asset with a ratio and no symbol or the reverse. A subscription right of the first asset received (``direito_*``) is valued as the base values
    the rights of every other window (E10): ratio × last close seen up to the exit."""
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
            parts, right = [], _right(x, key)
            for i, (ratio, symbol) in enumerate(assets):
                series, start, end, value = _acquirer(bars, symbol, x["simbolo_b3"], last["date"] if i else _since(x, last["date"], key), x["exit"], key,
                                                       right if i == 0 else None)
                exit_value += ratio * value
                if i == 0:
                    exit_volume = end["volume"]
                own_day = f" (sem os proventos anteriores: {x['ativo_desde_documento']})" if i == 0 and x.get("ativo_desde") else ""
                parts.append(f"{ratio:g} de {symbol}" + (f" (série {series})" if series != symbol else "")
                             + ("" if start["date"] == last["date"] else " a partir do primeiro pregão")
                             + f", em {start['date']} com volume {start['volume']:g}"
                             + own_day + (f", com {right['ratio']:g} direito de subscrição por ação (ex em {right['ex']}) a R$ {right['price']:g} em {right['seen']} "
                                f"({right['source']})" if right and i == 0 else ""))
            if not assets:
                kind = base["correction_type"] = "opa_cash_exit"  # nothing received trades on the B3: documented values only, as a cash exit
            parts += [external_text] if external_text else []
            text = ("troca por " + " e ".join(parts) + (f", mais {cash_text} em dinheiro" if cash_text else "")
                    + (" por ação, avaliada na saída da janela com os proventos dos ativos recebidos na B3" if assets
                       else " por ação, valores documentados mantidos até a saída da janela"))
        if not (entry_value > 0 and exit_value > 0):
            raise ValueError(f"Valor de saída ou de entrada não positivo: {key}")
        out.append({**base, "entry_adjusted": entry_value, "exit_adjusted": exit_value, "entry_volume": first["volume"], "exit_volume": exit_volume,
                    "return": exit_value / entry_value - 1, "evidence": f"{RULE}: {text}; {doc}" + (
                        f"; o dinheiro inclui o provento do último pregão de R$ {final:g} ({x['provento_final_documento']})" if (final := _number(x["provento_final"])) else "")
                    + (f"; ressalva: {note}" if (note := str(x["ressalva"] or "").strip()) else "")})
    return pl.DataFrame(out, schema=TYPED_SCHEMA).sort(KEY)
