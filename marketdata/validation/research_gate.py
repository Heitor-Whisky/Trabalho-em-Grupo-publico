"""Quality gate of the research deliveries: automatic checks of an estimation base and of the fundamentals panel, without changing data.

Each check returns a situation: ``ok``, ``alerta`` (to be read; never blocks) or ``falha`` (the delivery breaks a rule it promises).

Base (folder of prepare-estimation, with config_used.json):
- chaves: one row per company and signal quarter (base_principal) and per numeric firm and period (base_gretl);
- datas: reference < signal < entry < target <= exit (an exit moved back by the v15 endpoint roll, exit_roll_sessions > 0, only after the entry);
- sobreposicao_estrita: no return window of a company starts before the previous one ends (sharing the endpoint is allowed);
- indicadores_recalculados: each configured regressor recomputed from its components (same transform as the preparation);
- limiares: presence, liquidity coverage and statement age within the configured limits; since v15.5 also a presence below the main
  level (``MAIN_PRESENCE``) only in rows of the flexible level (liquidez_flexivel);
- valores_finitos: return and required regressors finite;
- contagens: summary.json matches the base;
- dicionario_gretl (falha) and dicionario_base (alerta): every exported column documented (entry or suffix rule);
- escala_na_base (with the panel): no base row among the panel rows with a suspected scale error (see below);
- escala_valor_mercado (alerta; v15.3): no market value of neighbor formations of a company (3 months apart) changing by about 100 or
  1000 times beyond the return of the window between them (|Δln ME − ln(1 + r) − k·ln 10| < ``MV_SCALE_TOL``, |k| >= 2): the share
  quantity of the documental capitalization read in thousands, or 100 times off (the 8 rows of the v15.2 audit). A break does not say
  which side is wrong, so it is an alert with the pairs in a table, never a row mark;
- fontes_retorno: how many returns are confirmed by a second source (column return_cross_check) and, optionally, by the daily
  returns of the Fama-French project (third source);
- disponibilidade_regressoras (falha; v15.5): no winsorized regressor value used for estimation with ``<name>_available_from`` after the
  signal date (the inadmissible ones are NA in the winsorized copy);
- meses_do_beta (falha; v15.5): ``beta_months`` at most ``BETA_MAX_MONTHS`` (a month counted twice in a succession splice, the ELPL3
  2017-12-31 case of the review of 28/10/2026);
- winsorizacao_nos_limites (falha; v15.5): every ``<variable>_winsor`` (and ``_winsor_w25``) inside the bounds of its date in
  limites_winsorizacao(.parquet, _w25.parquet).
Base, behind keys of ``quality_gate`` in config_used.json (v17; all off by default, and then the result is the one of the earlier versions):
- ``strict_checks``: indicadores_recalculados also reapplies features[].checks and inconsistent_flags with the logic of the preparation
  (a row that fails and still says ``_components_consistent`` is falha) and requires the dependencies of the required regressors; a column
  it would need and the base lacks goes to ``nao_verificadas`` (alerta) instead of being skipped. disponibilidade_regressoras covers the
  regressors without a winsorized copy (ln_assets, ln_me) in the rows of the complete_* sets that use them;
  completos_recalculados (falha): each complete_* recomputed from its regressors, as the preparation does;
  winsor_admissivel (falha): a winsorized copy is NA only where the value is not admissible, and with winsorization.na_inadmissible
  it is NA everywhere there;
- ``quantity_excursion`` (true or {"ratio", "band", "formations", "column", "event_columns"}): excursao_quantidade (alerta): the share quantity
  of a company moves more than ``EXCURSION_RATIO`` times between neighbor formations and comes back within ``EXCURSION_BAND`` of the
  earlier level in at most ``EXCURSION_FORMATIONS`` formations, with no capital event in the span. The quantity is ``column`` or, without
  it, the one the market value implies net of the window returns (the residual of escala_valor_mercado). Errors that are not a power of 10;
- ``reference_capitalization`` (a column name): capitalizacao_referencia (alerta): |ln(market_value / column)| above ln ``REFERENCE_CAP_RATIO``.
A column the two checks of scale need and the base lacks gives an alerta with ``executada`` false: the check did not run, it did not pass.
Panel (folder of release-panel):
- chaves_painel: one row per company and reference date;
- escala_suspeita: total assets more than ``SCALE_RATIO`` times above or below the company's median (the about 1000x errors of
  some ITRs); optional document transitions of AccountingControls.scale_alerts over the accounts (``contas``);
- identidade_contabil (with ``controles``): accounts restricted by an accounting identity divergence, by control;
- lacunas_identidade (with ``lacunas``): panel cells whose gap cause is an account identity divergence;
- dicionario_painel: columns without an entry in the panel dictionary (gap columns excluded);
- identidade_lucro_ttm and identidade_lucro_trimestre (alerta; achado A3 do estresse de 08/12/2026): net income
  (net_income_total) equal to profit before tax + income tax + discontinued operations, in the TTM and in the quarter. The engine
  chooses the twelve-month route of each of the four variables on its own (twelve months reported, quarter sum at the current cut,
  prior annual + current year to date - prior year to date, sum of the quarters accepted at their own cuts), so the four can come from
  different documents and stop adding up. A row is ``material`` when the difference is above ``PROFIT_IDENTITY_UNITS`` and
  ``PROFIT_IDENTITY_RELATIVE`` of the largest absolute term, ``arredondamento`` when only above the units; the table keeps both, the
  alert counts the material ones. A discontinued value NA counts as zero (column ``descontinuadas_na``); a column the check needs and
  the panel lacks gives an alerta with ``executada`` false.
Panel and base, the controls of the stress batteries of 08/12/2026 (``stress_controls``; alerta while a case has no recorded cause).
``run`` writes qualidade.json and the tables of the cases (Parquet) to the output folder.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import polars as pl

from marketdata.utils.dates import date_expr
from marketdata.validation import stress_controls

OK, ALERT, FAIL = "ok", "alerta", "falha"
SCALE_RATIO = 200.0
MV_SCALE_TOL, MV_SCALE_MIN_POWER = 0.2, 2
EXCURSION_RATIO, EXCURSION_BAND, EXCURSION_FORMATIONS = 1.6, 0.15, 8
EXCURSION_EVENTS = ("evento_societario", "restituicao_capital_na_janela")  # columns of a capital event in the window of a row
REFERENCE_CAP_RATIO = 2.0
BETA_MAX_MONTHS = 60
MAIN_PRESENCE = 0.95  # the main liquidity level of the formation (instrument_policy.minimum_presence); the flexible level goes to 0.90
SUFFIXES = ("_available_from", "_known_at_signal", "_cutoff_mark", "_routes", "_mixed_scope", "_components_consistent", "_admissible")
PREFIXES = ("source_entry_", "source_exit_")
SINGLE_SOURCE = ("somente_b3", "somente_yahoo", "sem_comparacao_b3_quebra")
PROFIT_IDENTITY_UNITS = 4000.0  # four units of the thousand scale: four terms rounded to the thousand
PROFIT_IDENTITY_RELATIVE = 0.005
PROFIT_TERMS = ("net_income_total", "profit_before_tax", "income_tax", "discontinued_profit")


def _check(code: str, situation: str, description: str, **details) -> dict:
    return {"checagem": code, "situacao": situation, "descricao": description, **details}


def _date(values):
    return pd.to_datetime(values, errors="coerce")


def _number(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame[column], errors="coerce")


def _gate_options(cfg: dict) -> dict:
    """The keys of ``quality_gate`` of the configuration (it may also be plain true)."""
    return cfg["quality_gate"] if isinstance(cfg.get("quality_gate"), dict) else {}


def documented(column: str, variables: set, wildcard_winsor: bool = True) -> bool:
    """A column is documented by its own entry or by a suffix rule of the preparation (metadata of a documented regressor)."""
    if column in variables:
        return True
    if column.startswith(PREFIXES):
        return True
    for suffix in SUFFIXES:
        if column.endswith(suffix) and column[: -len(suffix)] in variables:
            return True
    if wildcard_winsor and "_winsor" in column:
        return column.split("_winsor")[0] in variables
    return False


def scale_rows(panel: pl.DataFrame, ratio: float = SCALE_RATIO) -> pl.DataFrame:
    """Panel rows whose total assets are more than ``ratio`` times above or below the company's median."""
    cols = [c for c in ["company_id", "reference_date", "document_type", "observation_document", "assets"] if c in panel.columns]
    p = panel.select(cols).with_columns(pl.col("assets").cast(pl.Float64))
    p = p.with_columns(pl.col("assets").median().over("company_id").alias("company_median_assets"))
    p = p.with_columns((pl.col("assets") / pl.col("company_median_assets")).alias("ratio_to_median"))
    return p.filter((pl.col("ratio_to_median") > ratio) | (pl.col("ratio_to_median") < 1 / ratio)).sort("company_id", "reference_date")


def profit_identity_rows(panel: pl.DataFrame, window: str = "ttm", units: float = PROFIT_IDENTITY_UNITS,
                         relative: float = PROFIT_IDENTITY_RELATIVE) -> pl.DataFrame:
    """Rows where net income differs from profit before tax + income tax + discontinued operations (``window`` ttm or quarter).

    Only rows with net income, profit before tax and income tax present; a discontinued value NA counts as zero (the column
    ``descontinuadas_na`` says so). ``classe`` is material or arredondamento (see the module docstring)."""
    ni, pbt, tax, disc = (f"{t}_{window}" for t in PROFIT_TERMS)
    keys = [c for c in ["company_id", "reference_date", "document_type", "observation_document"] if c in panel.columns]
    p = panel.select(*keys, *[pl.col(c).cast(pl.Float64) for c in (ni, pbt, tax, disc)])
    p = p.filter(pl.col(ni).is_not_null() & pl.col(pbt).is_not_null() & pl.col(tax).is_not_null())
    p = p.with_columns((pl.col(ni) - pl.col(pbt) - pl.col(tax) - pl.col(disc).fill_null(0.0)).alias("diferenca"),
                       pl.col(disc).is_null().alias("descontinuadas_na"),
                       pl.max_horizontal(*[pl.col(c).abs() for c in (ni, pbt, tax, disc)]).alias("maior_termo"))
    p = p.filter(pl.col("diferenca").abs() > units)
    p = p.with_columns((pl.col("diferenca") / pl.col("maior_termo")).alias("diferenca_relativa"),
                       pl.when(pl.col("diferenca").abs() > relative * pl.col("maior_termo")).then(pl.lit("material"))
                       .otherwise(pl.lit("arredondamento")).alias("classe"))
    return p.drop("maior_termo").sort("company_id", "reference_date")


def profit_identity_check(panel: pl.DataFrame, window: str) -> tuple[dict, Optional[pl.DataFrame]]:
    code = f"identidade_lucro_{'ttm' if window == 'ttm' else 'trimestre'}"
    description = (f"Lucro líquido ({'TTM' if window == 'ttm' else 'trimestre'}) igual a LAIR + IR + descontinuadas; acima de "
                   f"{PROFIT_IDENTITY_UNITS:g} e de {PROFIT_IDENTITY_RELATIVE:.1%} do maior termo é material")
    needed = [f"{t}_{window}" for t in PROFIT_TERMS]
    missing = [c for c in needed if c not in panel.columns]
    if missing:
        return _check(code, ALERT, description, executada=False, colunas_ausentes=missing), None
    rows = profit_identity_rows(panel, window)
    material = rows.filter(pl.col("classe") == "material")
    return _check(code, ALERT if material.height else OK, description, executada=True, linhas_material=material.height,
                  empresas_material=material["company_id"].n_unique(), linhas_arredondamento=rows.height - material.height,
                  material_com_descontinuadas_na=int(material["descontinuadas_na"].sum())), rows


def market_value_scale_breaks(base: pd.DataFrame, tolerance: float = MV_SCALE_TOL, minimum_power: int = MV_SCALE_MIN_POWER) -> pl.DataFrame:
    """Neighbor formations of a company (3 months apart) whose market value changes by about 10^k, |k| >= ``minimum_power``, beyond the
    return of the window between them (return_future_pct of the earlier row): residual ln(ME_t / ME_t-1) − ln(1 + r_t-1 / 100)."""
    cols = ["company_id", "formation_date", "market_value", "return_future_pct"] + [c for c in ["estimation_id", "name"] if c in base.columns]
    b = base[cols].assign(formation_date=_date(base.formation_date)).sort_values(["company_id", "formation_date"])
    g = b.groupby("company_id")
    previous = pd.DataFrame({"previous_formation_date": g.formation_date.shift(), "previous_market_value": g.market_value.shift(),
                             "previous_return_pct": g.return_future_pct.shift()})
    b = pd.concat([b, previous], axis=1)
    months = lambda d: d.dt.year * 12 + d.dt.month
    neighbor = (months(b.formation_date) - months(b.previous_formation_date)) == 3
    mv, prev = pd.to_numeric(b.market_value, errors="coerce"), pd.to_numeric(b.previous_market_value, errors="coerce")
    residual = np.log(mv.where(mv > 0) / prev.where(prev > 0)) - np.log1p(pd.to_numeric(b.previous_return_pct, errors="coerce") / 100)
    b["residual_ln"] = residual.where(neighbor)
    b["power_of_ten"] = np.round(b.residual_ln / np.log(10))
    hit = (b.power_of_ten.abs() >= minimum_power) & ((b.residual_ln - b.power_of_ten * np.log(10)).abs() < tolerance)
    out = b[hit].assign(power_of_ten=lambda f: f.power_of_ten.astype("int64"), formation_date=lambda f: f.formation_date.dt.date,
                        previous_formation_date=lambda f: f.previous_formation_date.dt.date)
    return pl.from_pandas(out.reset_index(drop=True))


def quantity_excursions(base: pd.DataFrame, ratio: float = EXCURSION_RATIO, band: float = EXCURSION_BAND, formations: int = EXCURSION_FORMATIONS,
                        column: Optional[str] = None, events: tuple = EXCURSION_EVENTS) -> pl.DataFrame:
    """Share quantity of a company moving more than ``ratio`` times between neighbor formations (3 months apart) and back within ``band``
    of the earlier level in at most ``formations`` formations: one row per excursion, ``com_evento`` when a row from the formation before
    it to the one that closes it has a capital event (a non-empty, non-false value in ``events``). The quantity is ``column`` or, without
    it, the one implied by the market value net of the return of each window (ln(ME_t / ME_t-1) − ln(1 + r_t-1 / 100)). A missing step
    starts a new series. Not a power of 10: an excursion of 11 times passes escala_valor_mercado."""
    b = base.assign(formation_date=_date(base.formation_date)).sort_values(["company_id", "formation_date"], kind="stable")
    months = b.formation_date.dt.year * 12 + b.formation_date.dt.month
    neighbor = b.company_id.eq(b.company_id.shift()) & months.diff().eq(3)
    if column:
        quantity = _number(b, column)
        step = np.log(quantity.where(quantity > 0)).diff()
    else:
        mv = _number(b, "market_value")
        step = np.log(mv.where(mv > 0)).diff() - np.log1p(_number(b, "return_future_pct").shift() / 100)
    step = step.where(neighbor)
    event = pd.Series(False, index=b.index)
    for c in events:
        if c in b:
            event |= b[c].notna() & ~b[c].isin([False, ""])
    series = step.isna().cumsum()
    level = step.fillna(0).groupby(series).cumsum()
    frame = pd.DataFrame({"level": level, "event": event, "series": series})
    ids = b["estimation_id"] if "estimation_id" in b else b.company_id + "|" + b.formation_date.dt.strftime("%Y-%m-%d")
    rows = []
    for _, g in frame.groupby("series", sort=False):
        at, l, i = g.index, g.level.to_numpy(), 1
        while i < len(l):
            if abs(l[i] - l[i - 1]) > np.log(ratio):
                back = next((j for j in range(i + 1, min(i + formations + 1, len(l))) if abs(l[j] - l[i - 1]) < np.log(1 + band)), None)
                if back is not None:
                    rows.append({"company_id": b.company_id[at[i]], "first_formation": b.formation_date[at[i]].date(), "last_formation": b.formation_date[at[back - 1]].date(),
                                 "formations": back - i, "factor": float(np.exp(l[i] - l[i - 1])), "com_evento": bool(g.event.to_numpy()[i - 1:back + 1].any()),
                                 "linhas": ";".join(ids[at[k]] for k in range(i, back))})
                    i = back
            i += 1
    schema = {"company_id": pl.String, "first_formation": pl.Date, "last_formation": pl.Date, "formations": pl.Int64, "factor": pl.Float64, "com_evento": pl.Boolean, "linhas": pl.String}
    return pl.DataFrame(rows, schema=schema)


def excursion_check(base: pd.DataFrame, option) -> tuple[dict, Optional[pl.DataFrame]]:
    """Check excursao_quantidade of ``quality_gate.quantity_excursion`` (true or a dictionary of the arguments)."""
    spec = option if isinstance(option, dict) else {}
    column = spec.get("column")
    missing = [c for c in ["formation_date"] + ([column] if column else ["market_value", "return_future_pct"]) if c not in base]
    if missing:
        return _check("excursao_quantidade", ALERT, "Checagem não executada: coluna ausente na base", executada=False, colunas_ausentes=missing), None
    table = quantity_excursions(base, spec.get("ratio", EXCURSION_RATIO), spec.get("band", EXCURSION_BAND), spec.get("formations", EXCURSION_FORMATIONS),
                                column, tuple(spec.get("event_columns", EXCURSION_EVENTS)))
    open_ = table.filter(~pl.col("com_evento"))
    return _check("excursao_quantidade", ALERT if open_.height else OK,
                  "Nenhuma quantidade de ações sobe ou desce além do limite entre formações vizinhas e volta ao nível anterior sem evento de capital "
                  "(erro de quantidade fora de potências de 10; a excursão não diz qual lado está errado)",
                  executada=True, base_da_quantidade=column or "valor de mercado líquido do retorno", excursoes=open_.height, empresas=open_["company_id"].n_unique() if open_.height else 0,
                  linhas=int(open_["formations"].sum()) if open_.height else 0, com_evento=table.height - open_.height), table


def reference_capitalization_check(base: pd.DataFrame, column: str) -> tuple[dict, Optional[pl.DataFrame]]:
    """Check capitalizacao_referencia of ``quality_gate.reference_capitalization``: market value against the reference capitalization."""
    if column not in base or "market_value" not in base:
        return _check("capitalizacao_referencia", ALERT, "Checagem não executada: coluna ausente na base", executada=False,
                      colunas_ausentes=[c for c in [column, "market_value"] if c not in base]), None
    mv, reference = _number(base, "market_value"), _number(base, column)
    gap = np.log(mv.where(mv > 0) / reference.where(reference > 0))
    hit = gap.abs() > np.log(REFERENCE_CAP_RATIO)
    keep = [c for c in ["estimation_id", "company_id", "formation_date", "market_value", column] if c in base]
    table = pl.from_pandas(base.loc[hit, keep].assign(ln_razao=gap[hit]).reset_index(drop=True))
    compared = int(gap.notna().sum())
    return _check("capitalizacao_referencia", ALERT if table.height or not compared else OK,
                  f"Valor de mercado a menos de {REFERENCE_CAP_RATIO:g} vezes da capitalização de referência (a referência não é gabarito)",
                  executada=bool(compared), coluna=column, comparadas=compared, sem_referencia=len(base) - compared, divergentes=table.height,
                  empresas=table["company_id"].n_unique() if table.height else 0), table


def scale_transitions(accounts: Path) -> pl.DataFrame:
    """Document transitions with several balance-sheet accounts changing by about 1000x (AccountingControls.scale_alerts).

    The candidate accounts carry the raw value in ``analytic_value``. A transition does not say which side is wrong (an error stretch
    starts and ends with one), so it is an alert, never a row mark."""
    from marketdata.services.accounting_controls import AccountingControls
    cols = ["canonical_id", "company_id", "document_id", "reference_date", "filing_date", "filing_version", "statement_type", "consolidated",
            "account_code", "end_date", "exercise_order", "currency", "scale"]
    scan = pl.scan_parquet(accounts)
    names = scan.collect_schema().names()
    value = "raw_analytic_value" if "raw_analytic_value" in names else "analytic_value"
    frame = scan.select(cols + [value]).filter(pl.col("statement_type").is_in(["BPA", "BPP"])).collect()
    frame = frame.with_columns(pl.col(value).cast(pl.Float64).alias("raw_analytic_value"))
    if value != "raw_analytic_value":
        frame = frame.drop(value)
    return AccountingControls().scale_alerts(frame)


def recompute_feature(frame: pd.DataFrame, feature: dict) -> pd.Series:
    """The regressor as the preparation computes it from its source columns."""
    raw = pd.to_numeric(frame[feature["source"]], errors="coerce")
    op = feature["transform"]
    if op == "log_positive":
        return np.log(raw.where(raw > 0))
    if op == "percent":
        return raw * 100
    if op == "identity":
        return raw
    if op in ("ratio_percent", "ratio"):
        den = pd.to_numeric(frame[feature["denominator"]], errors="coerce")
        finite = lambda s: np.isfinite(s)
        num = raw.where(finite(raw) & raw.gt(0)) if feature.get("positive_numerator") else raw.where(finite(raw))  # v12.3
        return (100 if op == "ratio_percent" else 1) * num / den.where(finite(den) & den.gt(0))
    if op == "log_ratio":  # v17 (ln_bm): both positive
        den = pd.to_numeric(frame[feature["denominator"]], errors="coerce")
        return np.log(raw.where(np.isfinite(raw) & raw.gt(0)) / den.where(np.isfinite(den) & den.gt(0)))
    raise ValueError("Transformação desconhecida: " + op)


CHECK_OPERANDS = {"ratio": ("target", "numerator", "denominator"), "mean": ("target", "left", "right"),
                  "ttm_bridge": ("target", "current", "annual", "comparative", "assets")}


def failed_check(frame: pd.DataFrame, rule: dict) -> pd.Series:
    """Rows where a rule of features[].checks fails, as the preparation applies it: missing operands stay missing, never a disagreement."""
    n = lambda key: _number(frame, rule[key])
    if rule["operation"] == "ttm_bridge":
        assets = n("assets")
        return ((n("target") - (n("current") + n("annual") - n("comparative"))) / assets.where(np.isfinite(assets) & assets.gt(0))).abs().gt(rule["tolerance"])
    expected = n("numerator") / n("denominator").where(n("denominator").gt(0)) if rule["operation"] == "ratio" else (n("left") + n("right")) / 2
    target = n("target")
    present = np.isfinite(target) & np.isfinite(expected)
    return present & ~np.isclose(target, expected, rtol=rule.get("rtol", 1e-10), atol=rule.get("atol", 1e-10), equal_nan=False)


def component_violations(base: pd.DataFrame, feature: dict) -> tuple[dict, list]:
    """What the preparation would refuse in a regressor and the base accepts (quality_gate.strict_checks): rows failing a rule of ``checks`` or
    with an ``inconsistent_flags`` column and still marked consistent, and rows of a required regressor with a dependency not finite.
    The second value lists the columns needed and absent from the base."""
    name, counts, absent = feature["name"], {}, []
    mark = name + "_components_consistent"
    consistent = base[mark].eq(True) if mark in base else pd.Series(True, index=base.index)
    def count(key, rows):
        if int(rows.sum()):
            counts[key] = counts.get(key, 0) + int(rows.sum())
    for rule in feature.get("checks", []):
        if rule["operation"] not in CHECK_OPERANDS:
            raise ValueError("Checagem de componente desconhecida: " + rule["operation"])
        missing = [rule[k] for k in CHECK_OPERANDS[rule["operation"]] if rule[k] not in base]
        absent += missing
        if not missing:
            count("falha_de_componentes_marcada_consistente", failed_check(base, rule) & consistent)
    for flag in feature.get("inconsistent_flags", []):
        if flag not in base or name not in base:
            absent += [c for c in (flag, name) if c not in base]
        else:
            count("marca_de_inconsistencia_marcada_consistente", base[flag].eq(True) & np.isfinite(_number(base, name)) & consistent)
    for dependency in feature.get("dependencies", []):
        if dependency not in base:
            absent.append(dependency)
        elif feature.get("required", True):
            count("dependencia_nao_finita", ~np.isfinite(_number(base, dependency)))
    return counts, list(dict.fromkeys(absent))


def _gretl_aliases(cfg: dict) -> dict:
    return (cfg.get("gretl_export") or {}).get("columns", {})


def return_sources(base: pd.DataFrame, ff3_daily: Optional[Path] = None) -> tuple[dict, Optional[pl.DataFrame]]:
    """Second source per window (return_cross_check) and, with ``ff3_daily``, a third one: the Fama-French project's daily adjusted
    returns compounded over the same window (entry exclusive, exit inclusive), compared within 1 p.p."""
    if "return_cross_check" not in base:
        return _check("fontes_retorno", ALERT, "Base sem a coluna return_cross_check: conferência entre fontes não registrada"), None
    counts = base.return_cross_check.fillna("sem_registro").value_counts().to_dict()
    single = int(base.return_cross_check.isin(SINGLE_SOURCE).sum())
    details = {"por_resultado": {k: int(v) for k, v in sorted(counts.items(), key=lambda kv: -kv[1])},
               "fonte_unica": single, "fonte_unica_pct": round(100 * single / max(len(base), 1), 1)}
    table = None
    if ff3_daily is not None:
        tickers = sorted(base.ticker.dropna().unique().tolist())
        scan = pl.scan_parquet(ff3_daily)
        daily = scan.filter(pl.col("ticker").is_in(tickers)).select("ticker", date_expr("data", scan.collect_schema()["data"]).alias("data"), "ret_ajustado").collect()
        w = pl.from_pandas(base[["company_id", "formation_date", "ticker", "entry_date", "exit_date", "return_future_pct", "return_cross_check"]].assign(
            entry_date=_date(base.entry_date).dt.date, exit_date=_date(base.exit_date).dt.date, formation_date=_date(base.formation_date).dt.date))
        j = w.join(daily, on="ticker").filter((pl.col("data") > pl.col("entry_date")) & (pl.col("data") <= pl.col("exit_date")))
        agg = j.group_by("company_id", "formation_date").agg(pl.len().alias("dias"), pl.col("ret_ajustado").null_count().alias("nulos"),
                                                             ((1 + pl.col("ret_ajustado")).product() - 1).mul(100).alias("retorno_ff3_pct"))
        table = w.join(agg, on=["company_id", "formation_date"], how="left").with_columns(
            ((pl.col("nulos") == 0) & (pl.col("dias") >= 40)).fill_null(False).alias("ff3_comparavel"))
        table = table.with_columns((pl.col("retorno_ff3_pct") - pl.col("return_future_pct")).alias("diferenca_ff3_pp"))
        table = table.with_columns((pl.col("ff3_comparavel") & (pl.col("diferenca_ff3_pp").abs() <= 1)).alias("ff3_confirma_1pp"))
        comparable = table.filter(pl.col("ff3_comparavel"))
        single_rows = comparable.filter(pl.col("return_cross_check").is_in(list(SINGLE_SOURCE)))
        details["terceira_fonte_ff3"] = {"arquivo": str(ff3_daily), "janelas_comparaveis": comparable.height,
                                         "confirmadas_1pp": int(comparable["ff3_confirma_1pp"].sum()),
                                         "confirmadas_1pp_pct": round(100 * float(comparable["ff3_confirma_1pp"].mean()), 1) if comparable.height else None,
                                         "fonte_unica_comparaveis": single_rows.height, "fonte_unica_confirmadas_1pp": int(single_rows["ff3_confirma_1pp"].sum())}
    divergent = int(base.return_cross_check.eq("divergencia_1_5pp").sum())
    situation = ALERT if single or divergent else OK
    text = (f"{single} retornos ({details['fonte_unica_pct']}%) com uma fonte só e {divergent} com divergência de 1 a 5 p.p. entre Yahoo e B3"
            if situation == ALERT else "Todos os retornos confirmados por uma segunda fonte")
    return _check("fontes_retorno", situation, text, **details), table


def base_checks(folder: Path, panel: Optional[pl.DataFrame] = None, ff3_daily: Optional[Path] = None) -> tuple[list, dict]:
    folder = Path(folder)
    cfg = json.loads((folder / "config_used.json").read_text("utf8"))
    base = pl.read_parquet(folder / "base_principal.parquet").to_pandas()
    out, tables = [], {}
    h = cfg.get("horizon_months", 3)
    # keys
    dup = int(base.duplicated(["company_id", "signal_period"]).sum())
    gretl = folder / "base_gretl.parquet"
    aliases = _gretl_aliases(cfg)
    gdup = None
    if gretl.exists() and "firm_id" in aliases and "signal_period_id" in aliases:
        g = pl.read_parquet(gretl)
        gdup = int(g.select(aliases["firm_id"], aliases["signal_period_id"]).is_duplicated().sum())
    bad = dup + (gdup or 0)
    out.append(_check("chaves", FAIL if bad else OK, "Uma linha por companhia e trimestre do sinal (base) e por firma e período (Gretl)",
                      repetidas_base=dup, repetidas_gretl=gdup))
    # dates
    ref, sig = _date(base.reference_date), _date(base.signal_date)
    entry, target, exit_ = _date(base.entry_date), _date(base.target_date), _date(base.exit_date)
    rolled = base.exit_roll_sessions.fillna(0).gt(0) if "exit_roll_sessions" in base else pd.Series(False, index=base.index)
    wrong = ~((ref < sig) & (sig < entry) & (entry < target) & ((target <= exit_) | (rolled & (entry < exit_))))
    out.append(_check("datas", FAIL if wrong.any() else OK, "Referência < sinal < entrada < alvo <= saída", linhas_fora_de_ordem=int(wrong.sum())))
    # strict overlap of the return windows
    w = base.assign(_entry=entry, _exit=exit_).sort_values(["company_id", "_entry"])
    previous = w.groupby("company_id")._exit.transform(lambda s: s.cummax().shift())
    strict = int(w._entry.lt(previous).sum())
    shared = int(w._entry.eq(previous).sum())
    out.append(_check("sobreposicao_estrita", FAIL if strict else OK, "Nenhuma janela começa antes do fim da anterior da mesma companhia (extremo comum permitido)",
                      sobreposicoes_estritas=strict, extremos_comuns=shared))
    # regressors recomputed from components
    options = _gate_options(cfg)
    strict = bool(options.get("strict_checks"))
    mismatches, unverified = {}, {}
    for f in cfg.get("features", []):
        missing = [c for c in [f["name"], f["source"]] + ([f["denominator"]] if "denominator" in f else []) if c not in base]
        if strict:  # v17: checks and dependencies too, and no column skipped in silence
            counts, absent = component_violations(base, f)
            if counts:
                mismatches[f["name"]] = counts
            if missing or absent:
                unverified[f["name"]] = list(dict.fromkeys(missing + absent))
        if missing:
            continue
        expected = recompute_feature(base, f)
        actual = pd.to_numeric(base[f["name"]], errors="coerce")
        both = np.isfinite(expected) & np.isfinite(actual)
        differ = both & ~np.isclose(actual.where(both, 0), expected.where(both, 0), rtol=1e-9, atol=1e-9)
        only = np.isfinite(expected) ^ np.isfinite(actual)
        if int(differ.sum()) or int(only.sum()):
            mismatches[f["name"]] = {**mismatches.get(f["name"], {}), "valores_diferentes": int(differ.sum()), "presente_so_num_lado": int(only.sum())}
    out.append(_check("indicadores_recalculados", FAIL if mismatches else ALERT if unverified else OK, "Cada regressora recalculada a partir dos componentes, pela mesma transformação",
                      divergencias=mismatches, **({"nao_verificadas": unverified} if strict else {})))
    # configured thresholds
    limits = {}
    if cfg.get("minimum_presence") is not None:
        limits["presenca_abaixo_do_minimo"] = int(pd.to_numeric(base.presence, errors="coerce").lt(cfg["minimum_presence"]).sum())
    if "liquidez_flexivel" in base and "presence" in base:  # v15.5: below the main level only in the rows of the flexible level
        low = pd.to_numeric(base.presence, errors="coerce").lt(MAIN_PRESENCE)
        limits["presenca_abaixo_do_nivel_principal_fora_do_flexivel"] = int((low & ~base.liquidez_flexivel.fillna(False).astype(bool)).sum())
    if cfg.get("minimum_liquidity_coverage") is not None:
        limits["cobertura_abaixo_do_minimo"] = int(pd.to_numeric(base.coverage_fraction, errors="coerce").lt(cfg["minimum_liquidity_coverage"]).sum())
    if cfg.get("maximum_statement_age_days") is not None:
        limits["idade_acima_do_maximo"] = int(pd.to_numeric(base.statement_age_days, errors="coerce").gt(cfg["maximum_statement_age_days"]).sum())
    out.append(_check("limiares", FAIL if any(limits.values()) else OK, "Presença, cobertura de liquidez e idade da demonstração dentro dos limites configurados", **limits))
    required = ["return_future_pct"] + [f["name"] for f in cfg.get("features", []) if f.get("required", True) and f["name"] in base]
    nonfinite = {c: int((~np.isfinite(pd.to_numeric(base[c], errors="coerce"))).sum()) for c in required}
    nonfinite = {c: n for c, n in nonfinite.items() if n}
    out.append(_check("valores_finitos", FAIL if nonfinite else OK, "Retorno e regressoras obrigatórias finitos em todas as linhas", nao_finitos=nonfinite))
    summary_path = folder / "summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text("utf8"))
        same = summary.get("observations") == len(base) and summary.get("companies") == base.company_id.nunique()
        out.append(_check("contagens", OK if same else FAIL, "summary.json igual à base", resumo={"observations": summary.get("observations"), "companies": summary.get("companies")},
                          base={"observations": len(base), "companies": int(base.company_id.nunique())}))
    # dictionary
    dictionary = pl.read_parquet(folder / "dicionario.parquet")
    variables = set(dictionary["variable"].to_list())
    if gretl.exists():
        names = set(dictionary["gretl_name"].fill_null("").to_list()) - {""}
        missing = [c for c in pl.read_parquet_schema(gretl) if c not in names]
        out.append(_check("dicionario_gretl", FAIL if missing else OK, "Toda coluna do Gretl tem linha no dicionário (gretl_name)", sem_entrada=missing))
    undocumented = [c for c in base.columns if not documented(c, variables)]
    out.append(_check("dicionario_base", ALERT if undocumented else OK, "Colunas da base sem entrada no dicionário nem regra de sufixo",
                      quantidade=len(undocumented), colunas=undocumented))
    # scale
    if panel is not None and "assets" in panel.columns:
        suspicious = scale_rows(panel)
        keys = suspicious.select("company_id", pl.col("reference_date").cast(pl.String))
        inside = pl.from_pandas(base[["company_id", "reference_date"]].astype({"reference_date": str})).join(keys, on=["company_id", "reference_date"], how="semi")
        companies = base.company_id.isin(suspicious["company_id"].unique().to_list())
        out.append(_check("escala_na_base", FAIL if inside.height else OK,
                          f"Nenhuma linha da base entre as do painel com ativo mais de {SCALE_RATIO:g} vezes acima ou abaixo da mediana da companhia",
                          linhas_suspeitas_no_painel=suspicious.height, empresas_suspeitas=suspicious["company_id"].n_unique(),
                          linhas_suspeitas_na_base=inside.height, empresas_suspeitas_presentes_na_base=int(base.loc[companies, "company_id"].nunique())))
    if {"market_value", "return_future_pct", "formation_date"} <= set(base.columns):
        breaks = market_value_scale_breaks(base)
        tables["escala_valor_mercado"] = breaks
        out.append(_check("escala_valor_mercado", ALERT if breaks.height else OK,
                          "Nenhum valor de mercado de formações vizinhas da companhia muda cerca de 100 ou 1000 vezes além do retorno da janela entre elas "
                          "(quantidade de ações em milhares ou fora de escala; a quebra não diz qual lado está errado)",
                          quebras=breaks.height, empresas=breaks["company_id"].n_unique() if breaks.height else 0,
                          linhas=breaks["estimation_id"].to_list() if "estimation_id" in breaks.columns else []))
    if options.get("quantity_excursion"):  # v17: quantity errors that are not a power of 10
        check, table = excursion_check(base, options["quantity_excursion"])
        out.append(check)
        if table is not None:
            tables["excursao_quantidade"] = table
    if options.get("reference_capitalization"):
        check, table = reference_capitalization_check(base, options["reference_capitalization"])
        out.append(check)
        if table is not None:
            tables["capitalizacao_referencia"] = table
    check, table = return_sources(base, ff3_daily)
    out.append(check)
    if table is not None:
        tables["fontes_retorno_ff3"] = table
    out.extend(availability_beta_and_bounds(folder, base, cfg))
    if strict:
        out.extend(sets_and_winsor_checks(base, cfg))
    return out, tables


def sets_and_winsor_checks(base: pd.DataFrame, cfg: dict) -> list:
    """The v17 checks of quality_gate.strict_checks: each complete_* recomputed from its regressors and winsorized copies NA only where allowed."""
    wrong, unverified = {}, {}
    mixed = cfg.get("exclude_mixed_scope_features")
    for label, names in (cfg.get("feature_sets") or {}).items():
        needed = ["complete_" + label] + [n + s for n in names for s in ("", "_known_at_signal", "_components_consistent") + (("_mixed_scope",) if mixed else ())]
        absent = [c for c in needed if c not in base]
        if absent:
            unverified[label] = absent
            continue
        expected = pd.Series(True, index=base.index)
        for n in names:
            expected &= np.isfinite(_number(base, n)) & base[n + "_known_at_signal"].eq(True) & base[n + "_components_consistent"].eq(True)
            if mixed:
                expected &= ~base[n + "_mixed_scope"].eq(True)
        differ = int(expected.ne(base["complete_" + label].eq(True)).sum())
        if differ:
            wrong[label] = differ
    out = [_check("completos_recalculados", FAIL if wrong else ALERT if unverified else OK, "Cada complete_* recalculado a partir das suas regressoras, pela regra da preparação",
                  divergencias=wrong, nao_verificadas=unverified)]
    w = cfg.get("winsorization") or {}
    suffixes = ["_winsor"] + ["_winsor_" + a["label"] for a in cfg.get("winsorization_alternatives", [])]
    undue_na, undue_value = {}, {}
    for name in w.get("columns") or ["return_future_pct"] + [f["name"] for f in cfg.get("features", [])]:
        if name not in base:
            continue
        marked = name + "_admissible" in base
        admissible = base[name + "_admissible"].eq(True) if marked else np.isfinite(_number(base, name))
        for column in [name + s for s in suffixes if name + s in base]:
            values = _number(base, column)
            if int((values.isna() & admissible).sum()):
                undue_na[column] = int((values.isna() & admissible).sum())
            if marked and w.get("na_inadmissible") and int((values.notna() & ~admissible).sum()):
                undue_value[column] = int((values.notna() & ~admissible).sum())
    out.append(_check("winsor_admissivel", FAIL if undue_na or undue_value else OK, "Cópia winsorizada nula só onde o valor não é admissível, e nula em todos esses casos",
                      nulo_com_valor_admissivel=undue_na, presente_sem_ser_admissivel=undue_value))
    return out


def availability_beta_and_bounds(folder: Path, base: pd.DataFrame, cfg: dict) -> list:
    """The v15.5 checks: regressors available at the signal, beta months within the maximum, winsorized copies within their bounds."""
    out = []
    signal = _date(base.signal_date)
    late, unwinsorized = {}, []
    strict = bool(_gate_options(cfg).get("strict_checks"))
    for f in cfg.get("features", []):
        n, w = f["name"] + "_available_from", f["name"] + "_winsor"
        if n in base and w in base:
            bad = int((pd.to_numeric(base[w], errors="coerce").notna() & (_date(base[n]) > signal)).sum())
            if bad:
                late[f["name"]] = bad
        elif strict and n in base and f["name"] in base:  # v17: ln_assets, ln_me: no winsorized copy, so used in the complete_* sets with the regressor
            sets = ["complete_" + k for k, names in (cfg.get("feature_sets") or {}).items() if f["name"] in names and "complete_" + k in base]
            used = base[sets].eq(True).any(axis=1) if sets else pd.Series(True, index=base.index)
            unwinsorized.append(f["name"])
            bad = int((np.isfinite(_number(base, f["name"])) & used & (_date(base[n]) > signal)).sum())
            if bad:
                late[f["name"]] = bad
    out.append(_check("disponibilidade_regressoras", FAIL if late else OK,
                      "Nenhuma regressora winsorizada usada na estimação com disponibilidade depois da data do sinal", linhas_por_regressora=late,
                      **({"sem_copia_winsorizada": unwinsorized} if strict else {})))
    if "beta_months" in base:
        over = base.loc[pd.to_numeric(base.beta_months, errors="coerce").gt(BETA_MAX_MONTHS)]
        ids = over["estimation_id"].tolist() if "estimation_id" in over else []
        out.append(_check("meses_do_beta", FAIL if len(over) else OK, f"Beta estimado com no máximo {BETA_MAX_MONTHS} meses (nenhum mês contado duas vezes)",
                          linhas=ids[:20], quantidade=len(over)))
    outside = {}
    for name, suffix in (("limites_winsorizacao.parquet", "_winsor"), ("limites_winsorizacao_w25.parquet", "_winsor_w25")):
        path = folder / name
        if not path.exists():
            continue
        limits = pd.read_parquet(path).assign(signal_date=lambda x: _date(x.signal_date))
        for variable, g in limits.groupby("variable"):
            column = variable + suffix
            if column not in base:
                continue
            b = pd.DataFrame({"signal_date": signal, "v": pd.to_numeric(base[column], errors="coerce")}).merge(
                g[["signal_date", "lower", "upper"]], on="signal_date", how="left")
            tol = 1e-9 * (1 + b.v.abs())
            bad = int((b.v.notna() & (b.lower.notna() & (b.v < b.lower - tol) | b.upper.notna() & (b.v > b.upper + tol))).sum())
            if bad:
                outside[column] = bad
    out.append(_check("winsorizacao_nos_limites", FAIL if outside else OK, "Toda cópia winsorizada dentro dos limites da sua data", fora_dos_limites=outside))
    return out


def panel_checks(folder: Path, accounts: Optional[Path] = None, controls: Optional[Path] = None, gaps: Optional[Path] = None) -> tuple[list, dict, pl.DataFrame]:
    folder = Path(folder)
    panel = pl.read_parquet(folder / "painel_fundamentos.parquet")
    out, tables = [], {}
    dup = int(panel.select("company_id", "reference_date").is_duplicated().sum())
    out.append(_check("chaves_painel", FAIL if dup else OK, "Uma linha por companhia e data de referência", repetidas=dup))
    suspicious = scale_rows(panel)
    tables["escala_suspeita"] = suspicious
    by_type = suspicious.group_by("document_type").len().sort("document_type").to_dicts() if "document_type" in suspicious.columns else []
    out.append(_check("escala_suspeita", ALERT if suspicious.height else OK,
                      f"Ativo mais de {SCALE_RATIO:g} vezes acima ou abaixo da mediana da companhia (erro de escala de cerca de 1000x em ITR)",
                      linhas=suspicious.height, empresas=suspicious["company_id"].n_unique(), por_documento=by_type))
    if accounts is not None:
        transitions = scale_transitions(Path(accounts))
        tables["escala_transicoes"] = transitions
        out.append(_check("escala_transicoes", ALERT if transitions.height else OK,
                          "Mudanças de cerca de 1000x em várias contas do balanço entre documentos consecutivos (AccountingControls.scale_alerts)",
                          transicoes=transitions.height, empresas=transitions["company_id"].n_unique() if transitions.height else 0, contas=str(accounts)))
    if controls is not None:
        frame = pl.read_parquet(controls, columns=["canonical_id", "company_id", "treatment_timeline"]).filter(
            pl.col("treatment_timeline").str.contains("accounting_reconciliation_divergence", literal=True))
        rows = []
        for cid, company, timeline in frame.iter_rows():
            for state in json.loads(timeline):
                if state.get("quality_status") == "accounting_reconciliation_divergence":
                    for control in state.get("control_restrictions") or ["sem_controle_registrado"]:
                        rows.append({"company_id": company, "canonical_id": cid, "control": control, "available_date": state.get("available_date")})
        detail = pl.DataFrame(rows, schema={"company_id": pl.String, "canonical_id": pl.String, "control": pl.String, "available_date": pl.String})
        by = detail.group_by("company_id", "control").agg(pl.col("canonical_id").n_unique().alias("contas")).sort("company_id", "control")
        tables["identidade_contabil"] = by
        out.append(_check("identidade_contabil", ALERT if frame.height else OK,
                          "Contas restritas (NA) por divergência de identidade contábil nos controles; o valor não entra no painel",
                          contas=frame.height, empresas=frame["company_id"].n_unique(),
                          por_controle={r["control"]: r["contas"] for r in detail.group_by("control").agg(pl.col("canonical_id").n_unique().alias("contas")).sort("contas", descending=True).to_dicts()}))
    if gaps is not None:
        cells = pl.read_parquet(gaps, columns=["company_id", "reference_date", "variable", "causes"]).filter(pl.col("causes").list.contains("account_identity_divergence"))
        tables["lacunas_identidade"] = cells.group_by("variable").agg(pl.len().alias("celulas"), pl.col("company_id").n_unique().alias("empresas")).sort("celulas", descending=True)
        out.append(_check("lacunas_identidade", ALERT if cells.height else OK, "Células do painel vazias por divergência de identidade contábil",
                          celulas=cells.height, empresas=cells["company_id"].n_unique()))
    for window in ("ttm", "quarter"):
        check, rows = profit_identity_check(panel, window)
        out.append(check)
        if rows is not None:
            tables[check["checagem"]] = rows
    dictionary = folder / "dicionario.parquet"
    if dictionary.exists():
        variables = set(pl.read_parquet(dictionary)["variable"].to_list())
        undocumented = [c for c in panel.columns if "__gap" not in c and not documented(c, variables, wildcard_winsor=False)]
        out.append(_check("dicionario_painel", ALERT if undocumented else OK, "Colunas do painel sem entrada no dicionário (colunas de lacuna fora)",
                          quantidade=len(undocumented), colunas=undocumented))
    return out, tables, panel


def _causes_registry(causes: Optional[Path]) -> Optional[Path]:
    """The causes registry of the stress controls: the one given, else the project's one when it exists."""
    if causes is not None:
        return Path(causes)
    from marketdata.utils.paths import localizar
    found = localizar(stress_controls.REGISTRY)
    return found if found.exists() else None


def run(base: Optional[Path] = None, panel: Optional[Path] = None, output: Optional[Path] = None, accounts: Optional[Path] = None,
        controls: Optional[Path] = None, gaps: Optional[Path] = None, ff3_daily: Optional[Path] = None, causes: Optional[Path] = None,
        b3_events: Optional[Path] = None, yahoo_prices: Optional[Path] = None) -> dict:
    """Checks of a base and/or a panel delivery; with ``output``, writes qualidade.json and the case tables there.

    Also the controls of the stress batteries (``stress_controls``), with the causes of ``causes`` (by default the project's registry,
    versionado/live/causas_controles_estresse.json, when it exists); qualidade.json records which registry was read and its sha256.
    ``b3_events`` (folder of a B3 events collection) and ``yahoo_prices`` (the ``prices`` of the formation) feed the ex-date control of the
    base; without both it says it did not run."""
    if base is None and panel is None:
        raise ValueError("Informe a base, o painel ou os dois")
    result, tables = {"base": str(base) if base else None, "painel": str(panel) if panel else None, "checagens": {}}, {}
    registry = _causes_registry(causes)
    cause_list = stress_controls.load_causes(registry)
    result["registro_causas_estresse"] = ({"caminho": str(registry), "sha256": hashlib.sha256(registry.read_bytes()).hexdigest(),
                                           "causas": len(cause_list)} if registry is not None and registry.exists() else None)
    panel_frame = None
    if panel is not None:
        checks, t, panel_frame = panel_checks(Path(panel), accounts, controls, gaps)
        stress, st = stress_controls.panel_checks(panel_frame, cause_list)
        result["checagens"]["painel"] = checks + stress
        tables.update({"painel_" + k: v for k, v in t.items()})
        tables.update({"painel_estresse_" + k: v for k, v in st.items()})
    if base is not None:
        checks, t = base_checks(Path(base), panel_frame, ff3_daily)
        frame, dividends = pl.read_parquet(Path(base) / "base_principal.parquet"), None
        if b3_events is not None and yahoo_prices is not None:
            files = [Path(b3_events) / "eventos_dinheiro.parquet", Path(b3_events) / "emissores.parquet", Path(yahoo_prices)]
            dividends = stress_controls.dividend_windows(frame, *(pl.read_parquet(p) for p in files))
            result["insumos_proventos"] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        stress, st = stress_controls.base_checks(frame, cause_list, stress_controls.read_extra_rows(base), dividends)
        result["checagens"]["base"] = checks + stress
        tables.update({"base_" + k: v for k, v in t.items()})
        tables.update({"base_estresse_" + k: v for k, v in st.items()})
    every = [c for group in result["checagens"].values() for c in group]
    result["situacao"] = FAIL if any(c["situacao"] == FAIL for c in every) else ALERT if any(c["situacao"] == ALERT for c in every) else OK
    result["falhas"] = [c["checagem"] for c in every if c["situacao"] == FAIL]
    result["alertas"] = [c["checagem"] for c in every if c["situacao"] == ALERT]
    if output is not None:
        output = Path(output)
        output.mkdir(parents=True, exist_ok=True)
        for name, frame in tables.items():
            frame.write_parquet(output / f"{name}.parquet")
        result["tabelas"] = sorted(f"{name}.parquet" for name in tables)
        (output / "qualidade.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    return result
