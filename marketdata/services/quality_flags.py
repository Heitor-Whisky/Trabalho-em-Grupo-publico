"""Data-quality marks of the estimation base (v11.4): row flags, point-in-time FCA sector, state of the repeated-dividend test and the
rows of the scenarios that add windows to the main sample. Nothing here removes or changes a row of the main sample.

Used by estimation_preparation behind keys absent by default:
- ``quality_flags.flags``: boolean columns, each with its scenario ``sem_<name>`` (rows excluded only there) and a Gretl alias. Rules:
  ``below`` (column < threshold), ``scale`` (company row among the panel rows whose total assets are more than ``ratio`` times
  above or below the company's median; input ``scale_panel``), ``ratio_jump`` (current / prior above ``ratio`` or below its
  inverse, unless the ``unless`` column is true), ``age_above`` (formation date minus reference date above ``days``, unless the
  ``unless`` column is true) and ``column`` (copy of an existing boolean column);
- ``quality_flags.fca_sector``: sector of the latest FCA received up to the formation date (inputs ``fca_archives``) and its
  macro-sector by the configuration's sector_groups mapping plus ``mapping_extra``;
- ``quality_flags.dividend_test_state``: state of the v9 repeated-dividend test of each window (inputs ``v9_window_alerts`` and
  ``v9_returns``): the v9 test ran only on windows whose return comes from the B3 series and the v11 alerts left it null on the
  windows they added, so a null means "not tested" there and "no repetition" on a tested v9 window;
- ``extra_row_scenarios``: delisting windows with an assumed return and the suspended E10 subscription windows at their lower and upper
  bounds (inputs ``e10_reconstructions``), as rows to append to the main sample in a scenario.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import polars as pl

RULES = {"below", "scale", "ratio_jump", "age_above", "column"}
B3_SERIES = {"somente_b3", "corrigido_para_b3"}


def _day(values):
    return pd.to_datetime(values, errors="coerce").dt.strftime("%Y-%m-%d")


def _number(frame, column):
    if column not in frame:
        raise ValueError("Coluna ausente para a marca de qualidade: " + column)
    return pd.to_numeric(frame[column], errors="coerce")


def _unless(frame, column):
    if not column:
        return pd.Series(False, index=frame.index)
    if column not in frame:
        raise ValueError("Coluna 'unless' ausente para a marca de qualidade: " + column)
    return frame[column].fillna(False).astype(bool)


def flag_columns(panel: pd.DataFrame, flags: list, horizon: int, scale_panel: pd.DataFrame | None = None) -> pd.DataFrame:
    """The panel with one boolean column per configured flag (missing operands are False: a mark needs evidence)."""
    out = panel.copy()
    names = [f.get("name") for f in flags]
    if len(set(names)) != len(names) or any(not n for n in names):
        raise ValueError("quality_flags.flags requer nomes únicos")
    for f in flags:
        name, rule = f["name"], f.get("rule")
        if rule not in RULES:
            raise ValueError("Regra de marca de qualidade desconhecida: " + str(rule))
        if name in out:
            raise ValueError("Marca de qualidade já existe no painel: " + name)
        if rule == "below":
            flag = _number(out, f["column"].format(h=horizon)).lt(float(f["threshold"]))
        elif rule == "column":
            flag = out[f["column"]].fillna(False).astype(bool)
        elif rule == "ratio_jump":
            ratio = _number(out, f["current"]) / _number(out, f["prior"]).where(lambda s: s.gt(0))
            k = float(f["ratio"])
            flag = (ratio.gt(k) | ratio.lt(1 / k)) & ~_unless(out, f.get("unless"))
        elif rule == "age_above":
            age = (pd.to_datetime(out[f.get("date_column", "formation_date")]) - pd.to_datetime(out.reference_date)).dt.days
            flag = age.gt(int(f["days"])) & ~_unless(out, f.get("unless"))
        else:  # scale
            if scale_panel is None:
                raise ValueError("A marca de escala requer inputs.scale_panel")
            from marketdata.validation.research_gate import scale_rows
            rows = scale_rows(pl.from_pandas(scale_panel) if isinstance(scale_panel, pd.DataFrame) else scale_panel, float(f.get("ratio", 200)))
            keys = set(zip(rows["company_id"].to_list(), _day(pd.Series(rows["reference_date"].to_list()))))
            flag = pd.Series([k in keys for k in zip(out.company_id, _day(out.reference_date))], index=out.index)
        out[name] = flag.fillna(False).astype(bool)
    return out


def fca_sector_columns(panel: pd.DataFrame, archives: list, mapping: dict, date_column: str = "formation_date",
                       sector_name: str = "setor_fca_na_data", macro_name: str = "macrossetor_fca_na_data", registry_fallback=()) -> pd.DataFrame:
    """Sector of the latest FCA received up to the formation date and its macro-sector; labels without a macro-sector fail.

    ``registry_fallback``: FCA labels that are not an activity sector (e.g. "Cooperativas"); the sector column keeps the FCA text and the
    macro-sector comes from the row's registry sector (column ``sector``)."""
    from marketdata.services.sector_history import sector_as_of, sector_history
    history = sector_history(archives)
    rows = pl.DataFrame({"company_id": panel.company_id.astype(str).tolist(), date_column: pd.to_datetime(panel[date_column]).dt.date.tolist(),
                         "_row": list(range(len(panel)))})
    x = sector_as_of(rows, history, date_column).sort("_row")
    sectors = x["fca_sector"].to_list()
    fallback = set(registry_fallback)
    unmapped = sorted({s for s in sectors if s is not None and s not in mapping and s not in fallback})
    if unmapped:
        raise ValueError("Setores do FCA sem macrossetor: " + "; ".join(unmapped))
    registry = panel["sector"].tolist() if "sector" in panel else [None] * len(panel)
    out = panel.copy()
    out[sector_name] = sectors
    out[macro_name] = [None if s is None else mapping.get(r) if s in fallback else mapping.get(s) for s, r in zip(sectors, registry)]
    return out


FCA_SITUATION_COLUMNS = {"situacao_emissor": "situacao_emissor_fca_na_data", "situacao_registro": "situacao_registro_fca_na_data", "nome": "nome_fca_na_data"}


def fca_situation_columns(panel: pd.DataFrame, archives: list, date_column: str = "formation_date") -> pd.DataFrame:
    """Issuer situation, registry situation and name of the latest FCA received up to the formation date (task E9, 13/12/2026).

    The companies table gives today's name and registry situation; these columns give them as they were on the date (a company in
    judicial recovery, a cancelled registry, a former name). Null without an FCA received up to the date. Marks only: no row leaves."""
    from marketdata.services.sector_history import sector_as_of, sector_history
    rows = pl.DataFrame({"company_id": panel.company_id.astype(str).tolist(), date_column: pd.to_datetime(panel[date_column]).dt.date.tolist(),
                         "_row": list(range(len(panel)))})
    x = sector_as_of(rows, sector_history(archives), date_column).sort("_row")
    out = panel.copy()
    for source, name in (("fca_issuer_situation", "situacao_emissor"), ("fca_registry_situation", "situacao_registro"), ("fca_name", "nome")):
        out[FCA_SITUATION_COLUMNS[name]] = x[source].to_list()
    return out


def dividend_test_state(panel: pd.DataFrame, horizon: int, v9_alerts: pd.DataFrame, v9_returns: pd.DataFrame,
                        name: str = "provento_repetido_estado") -> pd.DataFrame:
    """State of the v9 repeated-dividend test of each window: nao_se_aplica (return not from the B3 series), nao_testado (B3-series
    window absent from the v9 alerts with the same instrument and dates), sem_repeticao (tested, nothing found) or the class found."""
    if "return_cross_check" not in panel or "provento_repetido_na_janela" not in panel:
        raise ValueError("dividend_test_state requer as colunas dos alertas de janela (return_cross_check, provento_repetido_na_janela)")
    r = v9_returns.loc[pd.to_numeric(v9_returns.horizon_months, errors="coerce").eq(horizon), ["company_id", "formation_date", "provider_symbol", "entry", "exit"]]
    v9 = v9_alerts[["company_id", "formation_date"]].assign(_day=_day(v9_alerts.formation_date)).drop(columns="formation_date").merge(
        r.assign(_day=_day(r.formation_date), _entry=_day(r.entry), _exit=_day(r.exit)).drop(columns=["formation_date", "entry", "exit"]),
        on=["company_id", "_day"], how="left", validate="one_to_one")
    tested = set(zip(v9.company_id, v9._day, v9.provider_symbol, v9._entry, v9._exit))
    keys = zip(panel.company_id, _day(panel.formation_date), panel.provider_symbol, _day(panel[f"entry_{horizon}m"]), _day(panel[f"exit_{horizon}m"]))
    seen = pd.Series([k in tested for k in keys], index=panel.index)
    b3 = panel.return_cross_check.isin(B3_SERIES)
    value = panel.provento_repetido_na_janela
    state = np.where(~b3, "nao_se_aplica", np.where(value.notna(), value.astype(object), np.where(seen, "sem_repeticao", "nao_testado")))
    out = panel.copy()
    out[name] = pd.Series(state, index=panel.index).where(panel.return_cross_check.notna(), None)
    return out


def _clip_by_date(rows: pd.DataFrame, bounds: list, by: str | None, names: list) -> pd.DataFrame:
    """Winsorized copies of ``names`` in ``rows`` with the bounds the base used (by date when ``by``)."""
    out = rows.copy()
    for name in names:
        own = [b for b in bounds if b["variable"] == name]
        if not own:
            continue
        if by:
            lower = {b[by]: b["lower"] for b in own}
            upper = {b[by]: b["upper"] for b in own}
            day = out[by].astype(str).str[:10]
            out[name + "_winsor"] = out[name].clip(day.map(lower), day.map(upper))
        else:
            out[name + "_winsor"] = out[name].clip(own[0]["lower"], own[0]["upper"])
    return out


def delisting_rows(state: pd.DataFrame, audit: pd.DataFrame, horizon: int | None = None) -> pd.DataFrame:
    """First window after the company's last row in the main sample without an observed return at the end of trading: the statement
    and the security pass every formation filter, the return is missing for lack of a price at an endpoint, and no later window of the
    company has a return (same rule as versionado/audits/melhorias_20261016/impacto/medir_impacto.py, measure H). A window whose horizon has not matured
    (``horizon_state`` horizon_not_matured: the last formation of a live base, whose return comes with the next market update) is never a delisting
    (Block 8, researcher's decision of 26/11/2026). The candidates come in date order, so such a window is always the last one of its company: dropping
    it after the choice is dropping it before.

    With ``horizon`` (the ``exclude_still_trading`` option of the scenario, 23/12/2026) a window whose share has a price at both ends but whose
    adjustment breaks inside it (``return_status_{horizon}m`` adjustment_break_in_window) is not a delisting either: the share kept trading, and
    what is missing is the adjustment. It is dropped before the choice, so a later window in which trading really ended is still found. Without
    it, the rule of v17."""
    s = state.copy()
    s["formation_date"] = pd.to_datetime(s.formation_date)
    last = s.loc[s.included_main].groupby("company_id").formation_date.max().rename("ultima_principal")
    cand = s.loc[s.accounting_usable & s.security_eligible & ~s.return_observed
                 & s.primary_exclusion.isin(["endpoint_not_observed", "instrument_or_return_unavailable"])].join(last, on="company_id", how="inner")
    # an empty join keeps ``company_id`` as the index name too, which the next join refuses: every exit may have a documented return (B1)
    cand = cand.loc[cand.formation_date.gt(cand.ultima_principal)].reset_index(drop=True)
    if horizon is not None:
        broken = audit.loc[audit[f"return_status_{horizon}m"].eq("adjustment_break_in_window"), ["company_id", "signal_date"]]
        broken = set(zip(broken.company_id, _day(broken.signal_date)))
        cand = cand.loc[[k not in broken for k in zip(cand.company_id, _day(cand.formation_date))]].reset_index(drop=True)
    later = s.loc[s.return_observed].groupby("company_id").formation_date.max().rename("ultimo_retorno")
    cand = cand.join(later, on="company_id", how="left")
    cand = cand.loc[cand.ultimo_retorno.isna() | cand.formation_date.gt(cand.ultimo_retorno)]
    first = cand.sort_values("formation_date").drop_duplicates("company_id", keep="first")[["company_id", "formation_date"]]
    a = audit.assign(_day=_day(audit.signal_date))
    out = a.merge(first.assign(_day=_day(first.formation_date))[["company_id", "_day"]], on=["company_id", "_day"], how="inner").drop(columns="_day")
    if "horizon_state" in out:
        out = out.loc[out.horizon_state.ne("horizon_not_matured")]
    return out


def e10_rows(audit: pd.DataFrame, reconstructions: pd.DataFrame, horizon: int, return_steps: set) -> pd.DataFrame:
    """Suspended E10 subscription windows that only miss the return (every formation filter passes) and whose window is the E10's
    (same instrument, entry and exit), with the lower bound (rights worth nothing) and the upper bound (rights at the observed price,
    or one tick when the right closed at the floor), in percent."""
    col = f"return_suspension_{horizon}m"
    if col not in audit:
        return audit.iloc[:0].assign(e10_lower_pct=[], e10_upper_pct=[])
    only_return = audit.exclusion_reasons.map(lambda r: "return_suspended" in r and not set(r) - set(return_steps))
    e10 = audit[col].fillna("").astype(str).str.startswith("E10")
    a = audit.loc[only_return & e10].assign(_day=_day(audit.signal_date), _entry=_day(audit.entry_date), _exit=_day(audit.exit_date))
    r = reconstructions.assign(_day=_day(reconstructions.formation_date), _entry=_day(reconstructions.entry), _exit=_day(reconstructions.exit))
    r = r[["company_id", "_day", "provider_symbol", "_entry", "_exit", "retorno_sem_direito", "retorno_reconstruido"]]
    x = a.merge(r, on=["company_id", "_day", "provider_symbol", "_entry", "_exit"], how="inner", validate="one_to_one")
    x["e10_lower_pct"] = pd.to_numeric(x.retorno_sem_direito, errors="coerce") * 100
    x["e10_upper_pct"] = pd.to_numeric(x.retorno_reconstruido, errors="coerce") * 100
    return x.drop(columns=["_day", "_entry", "_exit", "retorno_sem_direito", "retorno_reconstruido"])


def extra_rows_table(rows: pd.DataFrame, scenario: str, returns_pct, bounds: list, by: str | None, feature_names: list,
                     admissible, keep: list) -> pd.DataFrame:
    """Rows of one extra-row scenario: the formation-time regressors (winsorized with the base's bounds, NA where not admissible as in
    the base) and the scenario return in return_future_pct. The return is not winsorized: clipping would undo the assumption."""
    if not len(rows):
        return pd.DataFrame(columns=["scenario"] + keep)
    out = _clip_by_date(rows, bounds, by, feature_names)
    for name in feature_names:
        if name + "_winsor" in out:
            out.loc[~admissible(out, name), name + "_winsor"] = np.nan
    out["return_future_pct"] = returns_pct
    out["return_future_pct_winsor"] = returns_pct
    out.insert(0, "scenario", scenario)
    cols = ["scenario"] + [c for c in keep if c in out] + [c for f in feature_names for c in (f, f + "_winsor") if c in out]
    return out[list(dict.fromkeys(cols + ["return_future_pct", "return_future_pct_winsor"]))]
