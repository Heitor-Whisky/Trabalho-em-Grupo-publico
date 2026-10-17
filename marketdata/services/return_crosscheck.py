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
"""
import polars as pl

KEY = ["company_id", "formation_date"]
LABEL = {"b3_series": "corrigido_para_b3", "documental": "corrigido_documental", "opa_cash_exit": "saida_opa_dinheiro",
         "succession_documental": "corrigido_documental", "succession_documental_rights": "corrigido_documental"}
NEUTRAL = ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo",
           "corrigido_documental", "saida_opa_dinheiro"]
SPECIAL_BDI = ["05", "06", "07", "08", "58"]
AGREE, DIVERGE = 0.01, 0.05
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


def series_bars(paths, symbols):
    """B3 bars of ``symbols`` from the series files, the first file that has a (symbol, date) winning."""
    parts = [pl.scan_parquet(p).select(BAR_COLUMNS).filter(pl.col("provider_symbol").is_in(sorted(symbols))).collect() for p in paths]
    return pl.concat(parts).unique(["provider_symbol", "date"], keep="first")


def vista_sessions(vista_glob, tickers):
    """COTAHIST cash-market (010) sessions of ``tickers``: ticker, date (text) and BDI code."""
    return (pl.scan_parquet(vista_glob).filter(pl.col("ticker").is_in(sorted(tickers)) & (pl.col("market_type_code") == "010"))
            .select("ticker", "date", pl.col("bdi_code").cast(pl.String)).collect())


def lineage(ticker, predecessor_ticker):
    return [ticker] + (predecessor_ticker.split(">") if predecessor_ticker else [])


def classify(fresh, panel, bars, vista):
    """Alert rows of windows without an inherited row (the v11 ``new_rows`` rule)."""
    w = fresh.join(panel.select(KEY + ["ticker", "predecessor_ticker"]), on=KEY, how="left").with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".SA")).then(pl.col("ticker") + ".B3").otherwise(pl.col("provider_symbol")).alias("b3_symbol"))
    out = []
    for r in w.iter_rows(named=True):
        b = bars.filter(pl.col("provider_symbol") == r["b3_symbol"])
        inside = b.filter((pl.col("date") > r["entry"]) & (pl.col("date") <= r["exit"]))
        ends = b.filter(pl.col("date").is_in([r["entry"], r["exit"]]))
        if r["correction_type"] in LABEL:
            check = LABEL[r["correction_type"]]
        elif not r["provider_symbol"].endswith(".SA"):
            check = "somente_b3"
        elif ends.height < 2 or ends["adjusted_close"].null_count():
            check = "somente_yahoo"
        elif ends["adjustment_segment"].n_unique() > 1 or inside["break_reason"].drop_nulls().len():
            check = "sem_comparacao_b3_quebra"
        else:
            e = ends.sort("date")["adjusted_close"].to_list()
            diff = abs((e[1] / e[0] - 1) - r["return_yahoo_adj"])
            check = "concordante" if diff <= AGREE else "divergencia_1_5pp" if diff <= DIVERGE else "divergente_inconclusivo"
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


def relabel(alerts, w, decisions):
    """Label from verified decisions: ``decisions`` (KEY, provider_symbol, label, theme) of windows kept on the provider; applies to
    uncorrected windows with a non-neutral label different from the decision's, on the decision's security."""
    hits = (alerts.select(KEY + ["return_cross_check"]).join(decisions, on=KEY).join(w.select(KEY + ["provider_symbol", "correction_type"]), on=KEY, suffix="_w")
            .filter(~pl.col("return_cross_check").is_in(NEUTRAL) & (pl.col("label") != pl.col("return_cross_check")) & pl.col("correction_type").is_null()
                    & (pl.col("provider_symbol") == pl.col("provider_symbol_w"))))
    out = alerts.join(hits.select(KEY + ["label"]), on=KEY, how="left").with_columns(pl.coalesce("label", "return_cross_check").alias("return_cross_check")).drop("label")
    return out, hits.select(KEY + ["provider_symbol", pl.col("return_cross_check").alias("rotulo_anterior"), pl.col("label").alias("rotulo_novo"), "theme"])


def build(previous_alerts, previous_windows, returns, panel, corrections, previous_corrections, bars, vista, flags=None, decisions=None):
    """Alerts of a formation from the previous alerts. ``flags``: {column: frame of KEY} set on new windows (the previous rows keep
    their own); ``decisions``: optional verified labels (``relabel``). Returns (alerts, details)."""
    w = windows(returns, corrections)
    kept = inherit(previous_alerts, previous_windows, w, previous_corrections)
    fresh = w.join(kept.select(KEY), on=KEY, how="anti")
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
    return alerts, {"windows": w, "kept": kept, "added": added, "redone": redone, "relabeled": relabeled}
