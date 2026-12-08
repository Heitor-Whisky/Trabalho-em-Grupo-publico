"""Window alerts of the formation returns (``inputs.window_alerts`` of the estimation preparation).

v12 (B2): the rules of the audit chain that built the alerts from v9 to v11.2 (data/audits/revisao_v11*/alertas/
montar_alertas_janela*.py), as functions with their inputs passed in. One row per window with a return in the formation
(``return_yahoo_adj`` not null), key (company_id, formation_date):

- inheritance: a window identical to one of the previous alerts' formation (same provider symbol, entry and exit) keeps the
  previous row; its ``return_cross_check`` changes only when the window got a correction that the previous formation did not
  have (``LABEL``; a new suspension leaves it, and the window then has no return);
- new windows (new companies, windows whose instrument or endpoints changed): by the correction type when corrected;
  otherwise ``somente_b3`` on a B3 series, or, on the provider, the comparison with the B3 series of the same share at the
  same endpoints: ``concordante`` up to 1 pp, ``divergencia_1_5pp`` up to 5 pp, ``divergente_inconclusivo`` above,
  ``sem_comparacao_b3_quebra`` when the B3 series breaks in the window, ``somente_yahoo`` when it lacks an endpoint.
  The booleans come from the B3 bars in (entry, exit] (capital restitution, X mark without factor or bound event) and from
  the COTAHIST sessions in [entry, exit] of the window's codes and predecessors (special BDI 05-08 and 58). The repeated
  payment test is not redone here (``provento_repetido_na_janela`` and ``ret_alt_prov_rep_pct`` stay null);
- window flags (e.g. ``subscricao_banda_maior_1pp``): set on new windows by key; inherited windows keep theirs;
- labels by verified decision (``relabel``): a window that a verified theme kept on the provider takes the theme's label.
Every window with a return must end with exactly one classified row.

v17 (revision of 30/10/2026), each off by default: ``build(reapply_rule=True)`` redoes an inherited ``concordante`` that the current rule labels
``sem_comparacao_b3_quebra`` (``reapply_break_rule``); ``series_bars(single_source=True)`` refuses a symbol in two files and a repeated bar;
``break_bar_queue`` lists the break bars of the uncorrected provider windows, a queue for review (it corrects nothing).
"""
import polars as pl

from marketdata.utils.identifiers import b3_symbol_expr

KEY = ["company_id", "formation_date"]
LABEL = {"b3_series": "corrigido_para_b3", "documental": "corrigido_documental", "opa_cash_exit": "saida_opa_dinheiro",
         "delisting_exchange": "saida_troca_acoes", "delisting_last_trade": "saida_ultimo_negocio",
         "succession_documental": "corrigido_documental", "succession_documental_rights": "corrigido_documental"}
NEUTRAL = ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo",
           "corrigido_documental", "saida_opa_dinheiro", "saida_troca_acoes", "saida_ultimo_negocio"]
SPECIAL_BDI = ["05", "06", "07", "08", "58"]
AGREE, DIVERGE = 0.01, 0.05
BREAK_LIMIT = 0.10  # log move of a bar that counts as strong (the revision of 30/10/2026 used it for its 29 windows)
SCHEMA = {"company_id": pl.String, "formation_date": pl.Date, "return_cross_check": pl.String, "restituicao_capital_na_janela": pl.Boolean,
          "provento_repetido_na_janela": pl.String, "ret_alt_prov_rep_pct": pl.Float64, "marca_x_sem_fator_na_janela": pl.Boolean,
          "situacao_especial_na_janela": pl.Boolean, "dias_situacao_especial": pl.Int64, "bdi58_na_janela": pl.Boolean}
BAR_COLUMNS = ["provider_symbol", "date", "adjusted_close", "adjustment_segment", "events", "ex_marks", "distribution_changed", "ratio_event",
               "cash_event", "break_reason"]


def windows(returns, corrections):
    """Windows with a return (3-month horizon rows of retornos_formacao), with the correction type when corrected."""
    if "horizon_months" in returns.columns:
        returns = returns.filter(pl.col("horizon_months") == 3)
    w = returns.filter(pl.col("return_yahoo_adj").is_not_null()).select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
    return w.join(corrections.select(KEY + ["correction_type"]), on=KEY, how="left")


def series_bars(paths, symbols, single_source=False):
    """B3 bars of ``symbols`` from the series files, the first file that has a (symbol, date) winning. ``single_source`` (v17): each symbol must
    come from one file and each bar appear once, the rule of ``formation_panel.load_signal_reference_series`` (two files of a symbol may carry
    different adjustment bases, and first-file-wins would mix them)."""
    parts = [pl.scan_parquet(p).select(BAR_COLUMNS).filter(pl.col("provider_symbol").is_in(sorted(symbols))).collect() for p in paths]
    if single_source:
        owner = {}
        for path, part in zip(paths, parts):
            if part.select(pl.struct("provider_symbol", "date").is_duplicated().any()).item():
                raise ValueError(f"series_bars: barra repetida (símbolo e data) em {path}")
            for symbol in part["provider_symbol"].unique().sort().to_list():
                if symbol in owner:
                    raise ValueError(f"series_bars: o símbolo {symbol} está em dois arquivos ({owner[symbol]} e {path})")
                owner[symbol] = path
    return pl.concat(parts).unique(["provider_symbol", "date"], keep="first")


def lineage(ticker, predecessor_ticker):
    return [ticker] + (predecessor_ticker.split(">") if predecessor_ticker else [])


def _label(r, b):
    """``return_cross_check`` of the window ``r`` on the B3 bars ``b`` of its symbol (the rule of the module text)."""
    inside = b.filter((pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"]))
    ends = b.filter(pl.col("date").is_in([r["entry"], r["exit"]]))
    if r["correction_type"] in LABEL:
        return LABEL[r["correction_type"]]
    if not r["provider_symbol"].endswith(".SA"):
        return "somente_b3"
    if ends.height < 2 or ends["adjusted_close"].null_count():
        return "somente_yahoo"
    if ends["adjustment_segment"].n_unique() > 1 or inside["break_reason"].drop_nulls().len():
        return "sem_comparacao_b3_quebra"
    e = ends.sort("date")["adjusted_close"].to_list()
    diff = abs((e[1] / e[0] - 1) - r["return_yahoo_adj"])
    return "concordante" if diff <= AGREE else "divergencia_1_5pp" if diff <= DIVERGE else "divergente_inconclusivo"


def classify(fresh, panel, bars, vista):
    """Alert rows of windows without an inherited row (the v11 ``new_rows`` rule)."""
    w = fresh.join(panel.select(KEY + ["ticker", "predecessor_ticker"]), on=KEY, how="left").with_columns(
        pl.coalesce(b3_symbol_expr(), pl.col("provider_symbol")).alias("b3_symbol"))
    out = []
    for r in w.iter_rows(named=True):
        b = bars.filter(pl.col("provider_symbol") == r["b3_symbol"])
        inside = b.filter((pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"]))
        check = _label(r, b)
        x_marks = inside.filter(pl.col("distribution_changed").fill_null(False) & pl.col("ex_marks").fill_null("").str.contains("X")
                                & ~pl.col("ratio_event").fill_null(False) & ~pl.col("cash_event").fill_null(False) & pl.col("break_reason").is_null())
        days = vista.filter(pl.col("ticker").is_in(lineage(r["ticker"], r["predecessor_ticker"])) & (pl.col("date") >= str(r["entry"]))
                            & (pl.col("date") <= str(r["exit"])))
        special = days.filter(pl.col("bdi_code").is_in(SPECIAL_BDI))["date"].n_unique()
        out.append(dict(company_id=r["company_id"], formation_date=r["formation_date"], return_cross_check=check,
                        restituicao_capital_na_janela=bool(inside["events"].fill_null("").str.contains("REST CAP DIN").any()),
                        provento_repetido_na_janela=None, ret_alt_prov_rep_pct=None, marca_x_sem_fator_na_janela=x_marks.height > 0,
                        situacao_especial_na_janela=special > 0, dias_situacao_especial=special,
                        bdi58_na_janela=bool(days["bdi_code"].eq("58").any())))
    return pl.DataFrame(out, schema=SCHEMA) if out else pl.DataFrame(schema=SCHEMA)


def inherit(previous_alerts, previous_windows, w, previous_corrections):
    """Previous rows of the windows that did not change; relabeled when the window got a new (non-suspension) correction."""
    same = w.join(previous_windows.select(KEY + ["provider_symbol", "entry", "exit"]), on=KEY + ["provider_symbol", "entry", "exit"], how="semi").select(KEY)
    new_corr = (w.filter(pl.col("correction_type").is_not_null()).select(KEY + ["correction_type"])
                .join(previous_corrections.select(KEY), on=KEY, how="anti").filter(pl.col("correction_type") != "suspend"))
    return (previous_alerts.join(same, on=KEY, how="semi").join(new_corr, on=KEY, how="left")
            .with_columns(pl.col("correction_type").replace_strict(LABEL, default=None).fill_null(pl.col("return_cross_check")).alias("return_cross_check"))
            .drop("correction_type"))


def reapply_break_rule(kept, w, bars):
    """v17: an inherited ``concordante`` of an uncorrected window that the current rule labels ``sem_comparacao_b3_quebra`` takes that label. Only
    this change: other labels came from a review or from a rule of their own, and a window whose B3 bars are absent stays as it was. Returns the
    rows and the changes (KEY, provider_symbol, rotulo_anterior, rotulo_novo)."""
    rows = (w.filter(pl.col("correction_type").is_null()).join(kept.filter(pl.col("return_cross_check") == "concordante").select(KEY), on=KEY, how="semi")
            .with_columns(pl.coalesce(b3_symbol_expr(), pl.col("provider_symbol")).alias("b3_symbol")))
    hits = []
    for r in rows.iter_rows(named=True):
        if _label(r, bars.filter(pl.col("provider_symbol") == r["b3_symbol"])) == "sem_comparacao_b3_quebra":
            hits.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "provider_symbol": r["provider_symbol"]})
    changed = pl.DataFrame(hits, schema={"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String}).with_columns(
        pl.lit("concordante").alias("rotulo_anterior"), pl.lit("sem_comparacao_b3_quebra").alias("rotulo_novo"))
    out = kept.join(changed.select(KEY + ["rotulo_novo"]), on=KEY, how="left").with_columns(
        pl.coalesce("rotulo_novo", "return_cross_check").alias("return_cross_check")).drop("rotulo_novo")
    return out, changed


def relabel(alerts, w, decisions):
    """Label from verified decisions: ``decisions`` (KEY, provider_symbol, label, theme) of windows kept on the provider; applies to
    uncorrected windows with a non-neutral label different from the decision's, on the decision's security."""
    hits = (alerts.select(KEY + ["return_cross_check"]).join(decisions, on=KEY).join(w.select(KEY + ["provider_symbol", "correction_type"]), on=KEY, suffix="_w")
            .filter(~pl.col("return_cross_check").is_in(NEUTRAL) & (pl.col("label") != pl.col("return_cross_check")) & pl.col("correction_type").is_null()
                    & (pl.col("provider_symbol") == pl.col("provider_symbol_w"))))
    out = alerts.join(hits.select(KEY + ["label"]), on=KEY, how="left").with_columns(pl.coalesce("label", "return_cross_check").alias("return_cross_check")).drop("label")
    return out, hits.select(KEY + ["provider_symbol", pl.col("return_cross_check").alias("rotulo_anterior"), pl.col("label").alias("rotulo_novo"), "theme"])


def build(previous_alerts, previous_windows, returns, panel, corrections, previous_corrections, bars, vista, flags=None, decisions=None,
          reapply_rule=False):
    """Alerts of a formation from the previous alerts. ``flags``: {column: frame of KEY} set on new windows (the previous rows keep
    their own); ``decisions``: optional verified labels (``relabel``); ``reapply_rule`` (v17): see ``reapply_break_rule``, ``bars`` must then
    cover the inherited windows too. Returns (alerts, details)."""
    w = windows(returns, corrections)
    kept = inherit(previous_alerts, previous_windows, w, previous_corrections)
    fresh = w.join(kept.select(KEY), on=KEY, how="anti")
    reapplied = None
    if reapply_rule:
        kept, reapplied = reapply_break_rule(kept, w, bars)
    added = classify(fresh, panel, bars, vista)
    for column, keys in (flags or {}).items():
        added = (added.join(keys.select(KEY).unique().with_columns(pl.lit(True).alias(column)), on=KEY, how="left")
                 .with_columns(pl.col(column).fill_null(False)))
    missing = [c for c in previous_alerts.columns if c not in added.columns]
    if missing:
        raise ValueError(f"coluna dos alertas anteriores sem regra para as janelas novas (flags): {missing}")
    added = added.select(previous_alerts.columns)
    alerts = pl.concat([kept.select(previous_alerts.columns), added]).sort(KEY)
    relabeled = None
    if decisions is not None:
        alerts, relabeled = relabel(alerts, w, decisions)
    if alerts.select(KEY).is_duplicated().any() or alerts["return_cross_check"].null_count() or alerts.height != w.height:
        raise ValueError("alerta repetido, janela sem classificação ou janela com retorno sem alerta")
    redone = (added.select(KEY + ["return_cross_check"]).join(w.select(KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]), on=KEY)
              .join(panel.select(KEY + ["ticker"]), on=KEY, how="left")
              .join(previous_alerts.select(KEY + [pl.col("return_cross_check").alias("rotulo_anterior")]), on=KEY, how="left").sort(KEY))
    return alerts, {"windows": w, "kept": kept, "added": added, "redone": redone, "relabeled": relabeled, **({"reapplied": reapplied} if reapply_rule else {})}


QUEUE_COLUMNS = ["company_id", "formation_date", "provider_symbol", "entry", "exit", "b3_symbol", "date", "prev_date", "events", "break_reason", "ln_yahoo",
                 "ln_bruto", "razao_documentada", "fator_provento", "ln_esperado", "fator_residual", "situacao", "diverge"]


def break_bar_queue(w, provider_bars, b3_bars, documented=None, limit=BREAK_LIMIT):
    """Review queue of the break bars of the uncorrected provider windows (D8 of the revision of 30/10/2026): the month across a B3 break has no
    B3 return, so nothing compares the provider there. One row per (window, bar) in (entry, exit] with ``break_reason`` or a change of
    adjustment segment. Pure: frames in, frame out; no return is corrected here.

    ``w``: ``windows`` output; ``provider_bars``: provider_symbol, date, adjusted_close; ``b3_bars``: provider_symbol, date, close_raw (or close),
    adjustment_segment, break_reason, events, cash_per_share, share_ratio; ``documented``: optional provider_symbol (of the B3 series), date,
    razao_documentada (new shares per old one), from a document. Otherwise the ratio is the series' ``share_ratio`` when it differs from 1:
    a break with ratio 1 has none, which is what the break means (GSHP3 on 27/03/2019: BONIFICACAO without a ratio).

    ``ln_yahoo`` and ``ln_bruto``: log move of the adjusted provider close and of the raw B3 close between the B3 bar and the previous one;
    ``fator_provento``: (raw before - cash) / raw before; ``ln_esperado``: ln_bruto + ln(ratio) - ln(fator_provento), the provider's move if it
    applied everything documented; ``fator_residual``: (raw before - cash) / (raw after x ratio), the factor still needed for a flat day.
    ``situacao``: sem_barra_yahoo, sem_razao_documentada, diverge (|ln_yahoo - ln_esperado| > ``limit``) or confere. ``diverge`` also marks a bar
    without a ratio where the provider moved more than ``limit``: a matching ln_esperado proves nothing there, since the ratio is what is
    missing (GSHP3: the provider applied only the dividend, so it equals ln_bruto - ln(fator_provento) and still falls 66% in a day)."""
    raw = "close_raw" if "close_raw" in b3_bars.columns else "close"
    bars = b3_bars.sort("provider_symbol", "date").with_columns(
        *[pl.col(c).shift(1).over("provider_symbol").alias("prev_" + c) for c in ["date", raw, "adjustment_segment"]])
    bars = bars.filter(pl.col("break_reason").is_not_null() | (pl.col("adjustment_segment") != pl.col("prev_adjustment_segment")))
    bars = bars.select(pl.col("provider_symbol").alias("b3_symbol"), "date", "prev_date", "events", "break_reason", pl.col("cash_per_share").fill_null(0.0).alias("_cash"),
                       pl.col("share_ratio").fill_null(1.0).alias("_ratio"), pl.col(raw).alias("_raw"), pl.col("prev_" + raw).alias("_raw0"))
    if "correction_type" in w.columns:
        w = w.filter(pl.col("correction_type").is_null())
    q = (w.filter(pl.col("provider_symbol").str.ends_with(".SA")).select(KEY + ["provider_symbol", "entry", "exit"])
         .with_columns(b3_symbol_expr().alias("b3_symbol")).join(bars, on="b3_symbol", how="inner")
         .filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit"))))
    close = provider_bars.select("provider_symbol", "date", pl.col("adjusted_close").alias("_adj"))
    q = q.join(close, on=["provider_symbol", "date"], how="left").join(close.rename({"date": "prev_date", "_adj": "_adj0"}), on=["provider_symbol", "prev_date"], how="left")
    ratio = pl.when(pl.col("_ratio") != 1.0).then(pl.col("_ratio"))
    if documented is not None:
        if documented.select("provider_symbol", "date").is_duplicated().any():
            raise ValueError("Razão documentada repetida para o mesmo símbolo e pregão")
        q = q.join(documented.select(pl.col("provider_symbol").alias("b3_symbol"), "date", pl.col("razao_documentada").cast(pl.Float64).alias("_doc")),
                   on=["b3_symbol", "date"], how="left")
        ratio = pl.coalesce(pl.col("_doc"), ratio)
    q = q.with_columns(ratio.alias("razao_documentada"), (pl.col("_adj") / pl.col("_adj0")).log().alias("ln_yahoo"), (pl.col("_raw") / pl.col("_raw0")).log().alias("ln_bruto"),
                       ((pl.col("_raw0") - pl.col("_cash")) / pl.col("_raw0")).alias("fator_provento"))
    q = q.with_columns((pl.col("ln_bruto") + pl.col("razao_documentada").log() - pl.col("fator_provento").log()).alias("ln_esperado"),
                       ((pl.col("_raw0") - pl.col("_cash")) / (pl.col("_raw") * pl.col("razao_documentada").fill_null(1.0))).alias("fator_residual"))
    gap = (pl.col("ln_yahoo") - pl.col("ln_esperado")).abs() > limit
    q = q.with_columns(pl.when(pl.col("ln_yahoo").is_null()).then(pl.lit("sem_barra_yahoo"))
                       .when(pl.col("razao_documentada").is_null()).then(pl.lit("sem_razao_documentada"))
                       .when(gap).then(pl.lit("diverge")).otherwise(pl.lit("confere")).alias("situacao"))
    q = q.with_columns(((pl.col("situacao") == "diverge") | ((pl.col("situacao") == "sem_razao_documentada") & (pl.col("ln_yahoo").abs() > limit))).alias("diverge"))
    return q.select(QUEUE_COLUMNS).sort(KEY + ["date"])
