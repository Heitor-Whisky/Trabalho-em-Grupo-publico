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
Panel (folder of release-panel):
- chaves_painel: one row per company and reference date;
- escala_suspeita: total assets more than ``SCALE_RATIO`` times above or below the company's median (the about 1000x errors of
  some ITRs); optional document transitions of AccountingControls.scale_alerts over the accounts (``contas``);
- identidade_contabil (with ``controles``): accounts restricted by an accounting identity divergence, by control;
- lacunas_identidade (with ``lacunas``): panel cells whose gap cause is an account identity divergence;
- dicionario_painel: columns without an entry in the panel dictionary (gap columns excluded).
``run`` writes qualidade.json and the tables of the cases (Parquet) to the output folder.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import polars as pl

from marketdata.utils.dates import date_expr

OK, ALERT, FAIL = "ok", "alerta", "falha"
SCALE_RATIO = 200.0
MV_SCALE_TOL, MV_SCALE_MIN_POWER = 0.2, 2
BETA_MAX_MONTHS = 60
MAIN_PRESENCE = 0.95  # the main liquidity level of the formation (instrument_policy.minimum_presence); the flexible level goes to 0.90
SUFFIXES = ("_available_from", "_known_at_signal", "_cutoff_mark", "_routes", "_mixed_scope", "_components_consistent", "_admissible")
PREFIXES = ("source_entry_", "source_exit_")
SINGLE_SOURCE = ("somente_b3", "somente_yahoo", "sem_comparacao_b3_quebra")


def _check(code: str, situation: str, description: str, **details) -> dict:
    return {"checagem": code, "situacao": situation, "descricao": description, **details}


def _date(values):
    return pd.to_datetime(values, errors="coerce")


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
    raise ValueError("Transformação desconhecida: " + op)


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
    mismatches = {}
    for f in cfg.get("features", []):
        if f["name"] not in base or f["source"] not in base or ("denominator" in f and f["denominator"] not in base):
            continue
        expected = recompute_feature(base, f)
        actual = pd.to_numeric(base[f["name"]], errors="coerce")
        both = np.isfinite(expected) & np.isfinite(actual)
        differ = both & ~np.isclose(actual.where(both, 0), expected.where(both, 0), rtol=1e-9, atol=1e-9)
        only = np.isfinite(expected) ^ np.isfinite(actual)
        if int(differ.sum()) or int(only.sum()):
            mismatches[f["name"]] = {"valores_diferentes": int(differ.sum()), "presente_so_num_lado": int(only.sum())}
    out.append(_check("indicadores_recalculados", FAIL if mismatches else OK, "Cada regressora recalculada a partir dos componentes, pela mesma transformação",
                      divergencias=mismatches))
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
    check, table = return_sources(base, ff3_daily)
    out.append(check)
    if table is not None:
        tables["fontes_retorno_ff3"] = table
    out.extend(availability_beta_and_bounds(folder, base, cfg))
    return out, tables


def availability_beta_and_bounds(folder: Path, base: pd.DataFrame, cfg: dict) -> list:
    """The v15.5 checks: regressors available at the signal, beta months within the maximum, winsorized copies within their bounds."""
    out = []
    signal = _date(base.signal_date)
    late = {}
    for f in cfg.get("features", []):
        n, w = f["name"] + "_available_from", f["name"] + "_winsor"
        if n in base and w in base:
            bad = int((pd.to_numeric(base[w], errors="coerce").notna() & (_date(base[n]) > signal)).sum())
            if bad:
                late[f["name"]] = bad
    out.append(_check("disponibilidade_regressoras", FAIL if late else OK,
                      "Nenhuma regressora winsorizada usada na estimação com disponibilidade depois da data do sinal", linhas_por_regressora=late))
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
    dictionary = folder / "dicionario.parquet"
    if dictionary.exists():
        variables = set(pl.read_parquet(dictionary)["variable"].to_list())
        undocumented = [c for c in panel.columns if "__gap" not in c and not documented(c, variables, wildcard_winsor=False)]
        out.append(_check("dicionario_painel", ALERT if undocumented else OK, "Colunas do painel sem entrada no dicionário (colunas de lacuna fora)",
                          quantidade=len(undocumented), colunas=undocumented))
    return out, tables, panel


def run(base: Optional[Path] = None, panel: Optional[Path] = None, output: Optional[Path] = None, accounts: Optional[Path] = None,
        controls: Optional[Path] = None, gaps: Optional[Path] = None, ff3_daily: Optional[Path] = None) -> dict:
    """Checks of a base and/or a panel delivery; with ``output``, writes qualidade.json and the case tables there."""
    if base is None and panel is None:
        raise ValueError("Informe a base, o painel ou os dois")
    result, tables = {"base": str(base) if base else None, "painel": str(panel) if panel else None, "checagens": {}}, {}
    panel_frame = None
    if panel is not None:
        checks, t, panel_frame = panel_checks(Path(panel), accounts, controls, gaps)
        result["checagens"]["painel"] = checks
        tables.update({"painel_" + k: v for k, v in t.items()})
    if base is not None:
        checks, t = base_checks(Path(base), panel_frame, ff3_daily)
        result["checagens"]["base"] = checks
        tables.update({"base_" + k: v for k, v in t.items()})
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
