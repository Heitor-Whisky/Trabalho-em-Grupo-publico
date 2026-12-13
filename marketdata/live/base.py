"""Layers of the live base that depend on the accounting trail (Block 8, step 8.6): the v17 scripts of versionado/audits/didatico_v17_20261030,
which loaded the scripts of earlier versions and swapped their constants, as functions of explicit inputs and without fixed counts.

- ``lineage``: the lineage of the regressors (``inputs.lineage``): the trail rows of the variables the configuration's features read
  (``lineage_variables``), in the columns and types of v17. The preparation refuses a panel value without the same value here.
- ``known_revisions``: rows of the formation whose regressor cites a document with a later version already filed by the formation date
  (the v15.2 rule, step 1; mark ``revisao_conhecida_nao_usada``).
- ``ttm_conflicts``: TTM cells whose accepted-quarters sum fills routes that disagree (mark ``ttm_rotas_divergentes``). It needs the
  ``calculation_json`` of the full trail, which the published lineage of a live release leaves out.
- ``scope_equivalence``: the B3 rule of v15 (``inputs.scope_equivalence``): a TTM that sums quarters of both scopes is equivalent when the
  documents known at the cutoff show the two scopes equal, quarter by quarter.
- ``row_flags``: the marks per row (``inputs.row_flags``). Rule marks are recomputed on every row of the formation; the curated tables (the
  fixed v12.4 table, the capitalization logs, the FCO levels) are inputs and mark only the keys they list. ``curadoria_pendente`` marks the
  keys the curated layers never examined (absent from the anchor formation). With the release's documents, the rule marks of step 5c of the plan
  of 28/11/2026 (``PLAN_MARKS``): ``ttm_perimetro_misto`` (``mixed_perimeter``), ``exercicio_nao_civil`` (``noncalendar_fiscal_year``) and
  ``ttm_quebra_apresentacao`` (``presentation_break``).
- ``debt_without_leases``: the decision B2 of 08/12/2026 (PENDENCIAS 0q) on a base configuration: ``debt_assets_pct`` reads the gross debt
  without leases instead of 2.01.04 + 2.02.01 whole, in the features and in every sensitivity scenario.

On the v17 inputs each function gives the v17 output (versionado/audits/bloco8_20261126/base/controle_camadas.py). Outside the import closure of the
runs: it calls the services, never the reverse.
"""
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.services.estimation_preparation import lineage_dependencies

FK = ["company_id", "formation_date"]
PK = ["company_id", "reference_date"]
LINEAGE_KEY = ["company_id", "reference_date", "variable"]
LINEAGE_SCHEMA = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "value": pl.Float64, "result_available_from": pl.String,
                  "result_known_at_observation_cutoff": pl.Boolean, "accepted_series_source_scopes": pl.List(pl.String), "unit": pl.String,
                  "consolidated": pl.Boolean, "source_consolidated": pl.Boolean, "component_documents": pl.List(pl.String), "calculation_route": pl.String,
                  "reasons": pl.List(pl.String)}
# market columns of the configurations come from the formation, not from the accounting lineage
MARKET = {"beta_capm", "market_value", "mom_12_1", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml"}


def _day(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.String).str.slice(0, 10)


# --- configuration rules -------------------------------------------------------------------------------------------------------------

DEBT_FEATURE, DEBT_OLD, DEBT_NEW = "debt_assets_pct", "financial_debt_identified", "gross_debt_without_leases"
DEBT_TEXT = {"definition": "Dívida financeira bruta sem arrendamento, de curto e longo prazo, sobre ativo total",
             "formula": "100 × gross_debt_without_leases / assets",
             "limitation": ("Não é passivo total. Sem arrendamento (IFRS 16) para todas as companhias e anos, esteja ele dentro de 2.01.04/2.02.01 "
                            "ou em conta própria (decisão do pesquisador de 08/12/2026, PENDENCIAS 0q, B2); o arrendamento fica em coluna própria. "
                            "Não limitado a 100%.")}


def debt_without_leases(cfg: dict) -> dict:
    """A copy of the base configuration ``cfg`` with ``debt_assets_pct`` on ``gross_debt_without_leases`` (decision B2 of 08/12/2026), in
    ``features`` and in the features of every sensitivity scenario; every such feature must read ``financial_debt_identified`` over assets."""
    out = json.loads(json.dumps(cfg))
    groups = [out.get("features", [])] + [patch.get("features", []) for _, patch in out.get("sensitivity_scenarios", [])]
    hits = 0
    for features in groups:
        for f in features:
            if f.get("name") != DEBT_FEATURE:
                continue
            if f.get("source") != DEBT_OLD or f.get("denominator") != "assets":
                raise ValueError(f"{DEBT_FEATURE} lê {f.get('source')}/{f.get('denominator')}, não {DEBT_OLD}/assets")
            f["source"] = DEBT_NEW
            f.update({k: v for k, v in DEBT_TEXT.items() if k in f})
            if "component_units" in f:
                f["component_units"] = {(DEBT_NEW if k == DEBT_OLD else k): v for k, v in f["component_units"].items()}
            hits += 1
    if not hits:
        raise ValueError(f"configuração sem a variável {DEBT_FEATURE}")
    return out


# --- lineage -------------------------------------------------------------------------------------------------------------------------------

def lineage_variables(cfg: dict) -> list:
    """Accounting variables read by the features of a base configuration and of its sensitivity scenarios."""
    features = cfg.get("features", []) + [f for _, patch in cfg.get("sensitivity_scenarios", []) for f in patch.get("features", [])]
    return sorted({v for f in features for v in lineage_dependencies(f, cfg)} - MARKET)


def lineage(trail: Path, variables: list) -> pl.DataFrame:
    """Trail rows of ``variables`` in the lineage columns, sorted by (company, reference, variable)."""
    out = (pl.scan_parquet(trail).filter(pl.col("variable").is_in(list(variables))).select(list(LINEAGE_SCHEMA)).collect(engine="streaming")
           .cast(LINEAGE_SCHEMA).sort(LINEAGE_KEY))
    missing = sorted(set(variables) - set(out["variable"].unique()))
    if missing:
        raise ValueError("variáveis sem linhagem na trilha: " + ", ".join(missing))
    if out.select(LINEAGE_KEY).is_duplicated().any():
        raise ValueError("chave duplicada na linhagem")
    return out


# --- known revisions (v15.2, step 1) ---------------------------------------------------------------------------------------------------------

# accounting regressors of the basic and expanded models and their TTM operands (balance sheet items cite only the observation document)
REVISION_VARIABLES = ["net_income_total_ttm", "roa_ttm", "assets_average", "cfo_assets_ttm", "asset_turnover_ttm", "revenue_ttm_yoy",
                      "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"]
REVISION_COLUMNS = ["company_id", "formation_date", "reference_date", "variable", "documento_usado", "entrega_usado", "versao_conhecida_na_formacao",
                    "entrega_da_versao_conhecida"]


def known_revisions(formation: Path, lineage_rows: pl.DataFrame, documents: Path) -> pl.DataFrame:
    """One row per (formation row, regressor, cited document) whose document had a later version filed by the formation date, the latest of
    which the lineage does not also cite (then the old one was only a check)."""
    d = pl.read_parquet(documents).select("document_key", "company_id", "document_type", _day("reference_date").alias("reference_date"), "filing_version",
                                          _day("filing_date").alias("filing_date"))
    by_key = {r["document_key"]: r for r in d.iter_rows(named=True)}
    versions = {}
    for r in d.sort("filing_version").iter_rows(named=True):
        versions.setdefault((r["company_id"], r["document_type"], r["reference_date"]), []).append(r)
    f = pl.read_parquet(formation, columns=FK + ["reference_date"]).with_columns(_day("formation_date").alias("formation_date"), _day("reference_date").alias("reference_date"))
    lin = (lineage_rows.select("company_id", "reference_date", "variable", "component_documents").filter(pl.col("variable").is_in(REVISION_VARIABLES))
           .with_columns(pl.col("reference_date").str.slice(0, 10)))
    out = []
    for r in f.join(lin, on=PK, how="inner").iter_rows(named=True):
        cited = set(r["component_documents"] or [])
        for doc in sorted(cited):
            me = by_key.get(doc)
            if me is None:
                continue
            later = [v for v in versions.get((me["company_id"], me["document_type"], me["reference_date"]), [])
                     if v["filing_version"] > me["filing_version"] and v["filing_date"] <= r["formation_date"]]
            if later and later[-1]["document_key"] not in cited:
                out.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "reference_date": r["reference_date"], "variable": r["variable"],
                            "documento_usado": doc, "entrega_usado": me["filing_date"], "versao_conhecida_na_formacao": later[-1]["document_key"],
                            "entrega_da_versao_conhecida": later[-1]["filing_date"]})
    return pl.DataFrame(out, schema={k: pl.String for k in REVISION_COLUMNS}).sort(FK + ["variable", "documento_usado"])


# --- TTM routes that disagree ----------------------------------------------------------------------------------------------------------------

TTM_ROUTE, TTM_WARNING, TTM_CONFLICT = "sum_four_accepted_observation_quarters", "existing_ttm_scope_or_conflict_requires_resolution", '"comparison": "conflict"'
TTM_VARIABLES = ["revenue_ttm", "ebit_ttm", "cfo_ttm", "net_income_total_ttm", "net_income_owners_ttm"]


def ttm_conflicts(trail: Path) -> pl.DataFrame:
    """(company, reference, variable) of the TTM cells summed from accepted quarters whose comparison found a conflict."""
    c = pl.col("calculation_json")
    return (pl.scan_parquet(trail).filter((pl.col("calculation_route") == TTM_ROUTE) & pl.col("variable").is_in(TTM_VARIABLES)
                                          & pl.col("calculation_warnings").list.contains(TTM_WARNING) & c.str.contains(TTM_CONFLICT, literal=True))
            .select("company_id", _day("reference_date").alias("reference_date"), "variable").collect(engine="streaming"))


# --- B3 scope equivalence (v15) --------------------------------------------------------------------------------------------------------------

# the regressors read the engine ratios, which inherit the scopes of their numerator
SCOPE_RATIOS = {"net_income_total_ttm": "roa_ttm", "revenue_ttm": "asset_turnover_ttm", "cfo_ttm": "cfo_assets_ttm"}
SCOPE_FEATURES = {"roa_pct": ("net_income_total_ttm", "3.11", "DRE"), "asset_turnover": ("revenue_ttm", "3.01", "DRE"), "cfo_assets_pct": ("cfo_ttm", "6.01", "DFC_MI")}
SCOPE_RELATIVE, SCOPE_UNITS = 0.005, 4
SCOPE_RULE = "B3-v15"


def _equal(c, i, scale) -> bool:
    unit = 1000 if scale == "MIL" else 1
    return abs(c - i) <= max(SCOPE_RELATIVE * max(abs(c), abs(i)), SCOPE_UNITS * unit)


def _quarter(known: pl.DataFrame, documents: list, code: str, statement: str, scope: bool, end: str):
    """The quarter ending at end in one scope, from the given documents: the published three-month window, or YTD(end) - YTD(previous
    quarter end) (the year starting in January); None when the documents do not have it."""
    x = known.filter(pl.col("document_id").is_in(documents) & (pl.col("account_code") == code) & (pl.col("statement_type") == statement) & (pl.col("consolidated") == scope))
    if not x.height:
        return None
    e = date.fromisoformat(end[:10])
    start = (date(e.year, e.month - 2, 1) if e.month > 2 else date(e.year - 1, e.month + 10, 1)).isoformat()
    year_start = f"{e.year}-01-01"

    def pick(a, b):
        return x.filter((_day("start_date") == a) & (_day("end_date") == b))["v"]

    direct = pick(start, end[:10])
    if direct.len():
        return float(direct[0]), x["scale"][0]
    ytd = pick(year_start, end[:10])
    if not ytd.len():
        return None
    if start == year_start:
        return float(ytd[0]), x["scale"][0]
    prev = pick(year_start, (date.fromisoformat(start) - timedelta(days=1)).isoformat())
    return (float(ytd[0]) - float(prev[0]), x["scale"][0]) if prev.len() else None


def _windows(accounts: pl.DataFrame, document_ids: list, code: str, statement: str) -> list:
    """Windows of the account in the documents, with both scopes side by side (zero or absent consolidated left out)."""
    x = accounts.filter(pl.col("document_id").is_in(document_ids) & (pl.col("account_code") == code) & (pl.col("statement_type") == statement))
    if not x.height:
        return []
    p = x.pivot(on="consolidated", index=["document_id", "start_date", "end_date", "exercise_order", "scale"], values="v", aggregate_function="first")
    if "true" not in p.columns or "false" not in p.columns:
        return []
    return [w for w in p.sort("document_id", "start_date", "end_date", "exercise_order").iter_rows(named=True) if w["true"] not in (None, 0) and w["false"] is not None]


SCOPE_BATCH = 20  # companhias por lote: o calculation_json da trilha tem ~16 KB por linha (50 GB descomprimidos na rodada5)


def _scope_candidates(trail: Path) -> dict:
    """{(company_id, reference_date, variable): linha} das linhas com trimestres aceitos nos dois escopos; a linha leva os ``components`` já lidos do
    calculation_json, e não o JSON. A trilha é lida por lotes de companhias (13/12/2026: a leitura inteira passava de 10 GB na prova do C1); cada chave é
    de uma só companhia, então a última linha de cada chave é a mesma da leitura inteira."""
    rows = pl.scan_parquet(trail).filter(pl.col("variable").is_in([v for v, _, _ in SCOPE_FEATURES.values()])
                                         & pl.col("calculation_json").str.contains('"accepted_quarters_candidate"'))
    companies = rows.select("company_id").unique().collect(engine="streaming")["company_id"].sort().to_list()
    keep = {}
    for start in range(0, len(companies), SCOPE_BATCH):
        lin = rows.filter(pl.col("company_id").is_in(companies[start:start + SCOPE_BATCH])).select(
            "company_id", _day("reference_date").alias("reference_date"), "variable", "observation_document", "knowledge_date", "calculation_json").collect(engine="streaming")
        for r in lin.iter_rows(named=True):
            comps = (json.loads(r.pop("calculation_json")).get("accepted_quarters_candidate") or {}).get("components") or []
            if {c.get("consolidated") for c in comps} >= {True, False}:
                keep[(r["company_id"], r["reference_date"], r["variable"])] = r | {"components": comps}
        del lin
    return keep


def scope_equivalence(trail: Path, lineage_rows: pl.DataFrame, accounts: list, documents: Path) -> tuple:
    """(catalog, tested): the catalog of equivalent variables read by the preparation, and every tested variable with the reason of a refusal.
    ``accounts``: the basic, legacy and current candidate-account files of the run that made the trail."""
    trails = _scope_candidates(trail)
    rows = pl.DataFrame(list(trails), schema=["company_id", "reference_date", "variable"], orient="row").group_by("company_id", "reference_date").agg(pl.col("variable"))
    regimes = {r["document_key"]: r["regimes"] for r in pl.read_parquet(documents, columns=["document_key", "regimes"]).iter_rows(named=True)}
    acc = pl.concat([pl.scan_parquet(p).select(
        "company_id", pl.col("document_id").cast(pl.String), "document_key", "statement_type", "consolidated", "account_code", "start_date", "end_date",
        "exercise_order", "scale", "filing_date", pl.col("analytic_value").cast(pl.Float64).alias("v")) for p in accounts]).filter(
        pl.col("company_id").is_in(rows["company_id"].unique().to_list())).unique().collect()
    tested = []
    for r in rows.iter_rows(named=True):
        ref = str(r["reference_date"])[:10]
        for feature, (variable, code, statement) in SCOPE_FEATURES.items():
            if variable not in r["variable"]:
                continue
            lin = trails[(r["company_id"], ref, variable)]
            record = dict(company_id=r["company_id"], reference_date=ref, variable=variable, feature=feature)
            cutoff = str(lin["knowledge_date"])[:10]
            known = acc.filter((pl.col("company_id") == r["company_id"]) & (_day("filing_date") <= cutoff))
            components = lin["components"]
            individual = [c for c in components if c.get("consolidated") is False]
            if not individual:
                tested.append(record | dict(equivalente=False, motivo="sem_trimestre_individual_na_trilha"))
                continue
            observation = lin["observation_document"].split("|")[-1]

            def ids(c):
                return [d.split("|")[-1] for d in (c.get("component_documents") or [c["observation_document"]])]
            c_evidence, c_ok = [], True
            for c in [c for c in components if c.get("consolidated") is True]:  # (C) the mixed TTM is the individual-only TTM
                other = _quarter(known, ids(c), code, statement, False, c["reference_date"])
                if other is None or not _equal(c["value"], other[0], other[1]):
                    c_ok = False
                    break
                c_evidence.append(f"C {c['reference_date']}: c={c['value']:.0f} i={other[0]:.0f}")
            if c_ok:
                tested.append(record | dict(equivalente=True, motivo=None, trimestres_individuais=len(individual), documento_observacao=lin["observation_document"],
                                            corte=cutoff, evidencia="TTM misto igual ao só individual: " + "; ".join(c_evidence)))
                continue
            evidence, failures = [], []
            for c in individual:
                docs = c.get("component_documents") or [c["observation_document"]]
                if [d for d in docs if True in (regimes.get(d) or [])]:  # (A) the quarter's documents have the consolidated scope
                    other = _quarter(known, ids(c), code, statement, True, c["reference_date"])
                    if other is None or other[0] == 0:
                        failures.append(f"A:{c['reference_date']}:sem_consolidado_do_trimestre")
                    elif not _equal(other[0], c["value"], other[1]):
                        failures.append(f"A:{c['reference_date']}:consolidado_difere")
                    else:
                        evidence.append(f"A {c['reference_date']}: c={other[0]:.0f} i={c['value']:.0f}")
                else:  # (B) only the individual regime: the observation document shows both scopes equal
                    ws = _windows(known, [observation], code, statement)
                    current = [w for w in ws if w["exercise_order"] == "ÚLTIMO"]
                    bad = [w for w in ws if not _equal(w["true"], w["false"], w["scale"])]
                    if not current or bad:
                        failures.append(f"B:{c['reference_date']}:" + ("sem_acumulado_corrente" if not current else "consolidado_difere_no_documento_corrente"))
                    else:
                        evidence.append(f"B {c['reference_date']} (documentos só individuais): doc {observation} " + "; ".join(
                            f"{w['start_date']}..{w['end_date']} c={w['true']:.0f} i={w['false']:.0f}" for w in ws))
            tested.append(record | dict(equivalente=not failures, motivo=";".join(failures) or None, trimestres_individuais=len(individual),
                                        documento_observacao=lin["observation_document"], corte=cutoff, evidencia=" | ".join(dict.fromkeys(evidence)) or None))
    t = pl.DataFrame(tested, infer_schema_length=None).unique(LINEAGE_KEY, keep="first").sort(LINEAGE_KEY)
    catalog = t.filter(pl.col("equivalente")).select(*LINEAGE_KEY, "documento_observacao", "corte", "trimestres_individuais", "evidencia")
    scopes = lineage_rows.filter(pl.col("variable") == "assets_average").select(
        "company_id", pl.col("reference_date").str.slice(0, 10), pl.col("accepted_series_source_scopes").list.unique().list.len().alias("denominador_escopos"))
    ratios = catalog.join(scopes, on=PK, how="left").filter(pl.col("denominador_escopos") == 1).with_columns(
        pl.col("variable").replace_strict(SCOPE_RATIOS).alias("variable"),
        ("razão do motor sobre " + pl.col("variable") + " equivalente, com assets_average num só escopo").alias("evidencia")).drop("denominador_escopos")
    catalog = pl.concat([catalog, ratios]).sort(LINEAGE_KEY).with_columns(pl.lit(SCOPE_RULE).alias("regra"))
    return catalog, t


# --- marks per row ---------------------------------------------------------------------------------------------------------------------------

RUMO, RUMO_CANCELLATION = "BR_CVM_023450", "2016-12-19"
ALUPAR = "BR_CVM_021490"
V14_MARKS = ["liquidez_flexivel", "historico_menor_que_um_ano", "ativo_anterior_individual", "contexto_restrito_superado"]
V15_TYPES = {"capitalizacao_direitos_economicos": ["direitos_economicos_classe"], "capitalizacao_quantidade_documental": ["quantidade_documental_fora_do_ff3"]}
V17_MARKS = ["cfo_ponte_substituida", "cfo_ponte_na", "ttm_rotas_divergentes", "capitalizacao_v17_corrigida", "sucessao_v17"]
LIVE_MARKS = ["capitalizacao_viva_corrigida", "curadoria_pendente"]
# 5c of the plan of 28/11/2026: rule marks of the live base, with the documents of the release (FlagSources.documents)
PLAN_MARKS = ["ttm_perimetro_misto", "exercicio_nao_civil", "ttm_quebra_apresentacao"]
PERIMETER_VARIABLES = ["revenue", "net_income_total", "cfo"]  # the TTM operands of the regressors (SCOPE_FEATURES)
PERIMETER_LIMIT = 0.05


@dataclass(frozen=True)
class FlagSources:
    """Curated inputs of the marks. ``fixed``: the v12.4 table (absent keys read false); ``units``: the v12.4 capitalization log (type
    classes_pela_unit); ``capitalization_v15``, ``capitalization_v15_3`` and ``capitalization_v17``: the capitalization logs of those versions
    (by month of the market value, by month of the formation, by formation row); ``cfo_levels``: niveis_fco_v17.csv (by statement);
    ``successions``: the liquidity successions of the formation (a company with a predecessor of another issuer is a successor).
    Live only: ``live_capitalization``, logs of the live curation (company_id, ano_mes), by month of the market value; ``anchor``: the
    formation panel whose keys the curated layers examined (v17); ``documents``: the documents of the release, which turn on PLAN_MARKS."""
    fixed: Path
    units: Path
    capitalization_v15: Path
    capitalization_v15_3: Path
    capitalization_v17: Path
    cfo_levels: Path
    successions: Path
    live_capitalization: tuple = ()
    anchor: Optional[Path] = None
    documents: Optional[Path] = None


def mixed_perimeter(trail: Path, limit: float = PERIMETER_LIMIT) -> pl.DataFrame:
    """Statements of March, June and September whose own document presents the prior-year window (the comparative, ``*_ytd_same_doc_prior_year``)
    more than ``limit`` away from what the prior-year document reported for it (``*_ytd_same_doc`` one year earlier), for the TTM operands of the
    regressors. The TTM of such a statement adds the year to date of the new presentation to the rest of the prior year in the old one: after a
    spin-off or a discontinued operation the twelve months mix two perimeters (GPA 2021, Oi 2025, Hypera 2015, JSL 2021); a reclassification or a
    correction mixes two presentations. December is not marked: its TTM is the annual statement of one document. A difference against a zero
    original counts as 100%; a missing value marks nothing."""
    names = [f"{v}_ytd_same_doc" for v in PERIMETER_VARIABLES] + [f"{v}_ytd_same_doc_prior_year" for v in PERIMETER_VARIABLES]
    t = (pl.scan_parquet(trail).filter(pl.col("variable").is_in(names)).select("company_id", _day("reference_date").alias("reference_date"), "variable", "value")
         .collect(engine="streaming"))
    out = []
    for v in PERIMETER_VARIABLES:
        own = t.filter(pl.col("variable") == f"{v}_ytd_same_doc_prior_year").select(*PK, pl.col("value").alias("comparativo"))
        before = t.filter(pl.col("variable") == f"{v}_ytd_same_doc").select("company_id", pl.col("reference_date").alias("anterior"), pl.col("value").alias("original"))
        own = own.filter(~pl.col("reference_date").str.ends_with("12-31")).with_columns(
            pl.col("reference_date").str.to_date().dt.offset_by("-1y").dt.month_end().cast(pl.String).alias("anterior"))
        j = own.join(before, on=["company_id", "anterior"], how="inner").drop_nulls(["comparativo", "original"]).filter(
            pl.col("comparativo").is_finite() & pl.col("original").is_finite())
        gap = (pl.col("comparativo") - pl.col("original")).abs()
        j = j.with_columns(pl.when(pl.col("original") != 0).then(gap / pl.col("original").abs()).when(gap > 0).then(pl.lit(1.0)).otherwise(pl.lit(0.0)).alias("dif_rel"))
        out.append(j.filter(pl.col("dif_rel") > limit).select(*PK, pl.lit(f"{v}_ttm").alias("variable"), "anterior", "original", "comparativo", "dif_rel"))
    return pl.concat(out).sort(PK + ["variable"])


BREAK_CAUSE = "accepted_quarters_presentation_break"  # marketdata/services/accepted_quarters.PRESENTATION_BREAK


def presentation_break(trail: Path) -> pl.DataFrame:
    """PK of the TTM cells that held a revenue presentation break (step 5a, marketdata/live/breaks.py): the engine replaced the sum of four quarters
    by the accumulated route (warning) or left the cell empty with the cause (reason)."""
    t = pl.scan_parquet(trail)
    names = t.collect_schema().names()
    hit = pl.lit(False)
    for column in ("calculation_warnings", "reasons"):
        if column in names:
            hit = hit | pl.col(column).list.contains(BREAK_CAUSE).fill_null(False)
    return (t.filter(pl.col("variable").is_in(TTM_VARIABLES) & hit).select("company_id", _day("reference_date").alias("reference_date"), "variable")
            .collect(engine="streaming"))


def noncalendar_fiscal_year(formation: Path, documents: Path) -> pl.DataFrame:
    """FK of the formation rows with a DFP closing in a month other than December, filed by the formation date and referring to the twelve months
    that end at the row's statement (fiscal years of Estrela until 2011, Marambaia, and the issuers whose year ends in February, March or June).
    Their quarters and TTM follow the fiscal year of the documents, not the calendar."""
    d = (pl.read_parquet(documents).filter(pl.col("document_type") == "DFP").select("company_id", _day("reference_date").alias("dfp"), _day("filing_date").alias("filed"))
         .filter(pl.col("dfp").str.slice(5, 2) != "12"))
    f = pl.read_parquet(formation, columns=FK + ["reference_date"]).select("company_id", _day("formation_date").alias("formation_date"), _day("reference_date").alias("reference_date"))
    j = f.join(d, on="company_id", how="inner").with_columns(pl.col("reference_date").str.to_date().dt.offset_by("-1y").cast(pl.String).alias("since"))
    return j.filter((pl.col("dfp") > pl.col("since")) & (pl.col("dfp") <= pl.col("reference_date")) & (pl.col("filed") <= pl.col("formation_date"))).select(FK).unique().sort(FK)


def _read_csv(path: Path) -> pl.DataFrame:
    return pl.read_csv(path, infer_schema_length=0)


def _flag(frame: pl.DataFrame, hits: pl.DataFrame, name: str) -> pl.DataFrame:
    """``name`` = 'true' on the FK of ``hits`` (OR with the existing column), 'false' elsewhere."""
    hit = hits.select(FK).unique().with_columns(pl.lit(True).alias("@hit"))
    out = frame.join(hit, on=FK, how="left")
    old = pl.col(name) if name in frame.columns else pl.lit("false")
    return out.with_columns(pl.when(pl.col("@hit").fill_null(False)).then(pl.lit("true")).otherwise(old).alias(name)).drop("@hit")


def _quarterly(keys: pl.DataFrame) -> list:
    """Keys of a monthly log in a formation month (the log covers every month; only quarter-ends can have a formation row)."""
    return keys.filter(pl.col("ano_mes").str.slice(5, 2).is_in(["03", "06", "09", "12"])).sort("company_id", "ano_mes").rows()


def _successors(path: Path) -> list:
    s = _read_csv(path)
    return sorted(s.filter(pl.col("predecessor_company_id").is_not_null() & (pl.col("predecessor_company_id") != ""))["company_id"].unique().to_list())


def row_flags(formation: Path, trail: Path, revisions: pl.DataFrame, sources: FlagSources, conflicts: Optional[pl.DataFrame] = None) -> tuple:
    """(marks, report): one row per formation row, the columns of marcas_v17.csv (plus LIVE_MARKS with live sources), 'true'/'false' text.
    ``report`` lists, per curated table, the keys without a formation row (a curated key is never dropped silently)."""
    f = pl.read_parquet(formation)
    keys = f.select(pl.col("company_id"), _day("formation_date").alias("formation_date"))
    report = {}
    # v12.4: the fixed table
    fixed = _read_csv(sources.fixed)
    report["tabela_v12_4_sem_linha"] = fixed.select(FK).join(keys, on=FK, how="anti").rows()
    # v14: rules of the formation and of the trail
    v14 = f.select(*FK, _day("reference_date").alias("reference_date"), "occurrence_start", "selection_tier").with_columns(pl.col("formation_date").cast(pl.Date))
    fallback = (pl.col("selection_tier") == "fallback").fill_null(False)
    v14 = v14.with_columns(fallback.alias("liquidez_flexivel"), (((pl.col("formation_date") - pl.col("occurrence_start").str.to_date()).dt.total_days() < 365).fill_null(False)
                                                                 & fallback).alias("historico_menor_que_um_ano"))
    lin = (pl.scan_parquet(trail).filter(pl.col("variable").is_in(["assets_average", "roa_ttm", "net_income_total_ttm", "cfo_ttm", "cfo_assets_ttm"]))
           .select("company_id", _day("reference_date").alias("reference_date"), "variable", "calculation_warnings").collect(engine="streaming"))

    def has(w):
        return pl.col("calculation_warnings").list.contains(w)
    warnings = lin.group_by(PK).agg((has("prior_year_balance_individual_scope") & (pl.col("variable") == "assets_average")).any().alias("ativo_anterior_individual"),
                                    has("restricted_context_superseded").any().alias("contexto_restrito_superado"))
    v14 = v14.join(warnings, on=PK, how="left").with_columns(pl.col("ativo_anterior_individual").fill_null(False), pl.col("contexto_restrito_superado").fill_null(False))
    new = v14.select(*FK, *V14_MARKS).with_columns(pl.col("formation_date").cast(pl.String), *[pl.col(c).cast(pl.String).str.to_lowercase() for c in V14_MARKS])
    old = [c for c in fixed.columns if c not in FK]
    marks = new.join(fixed, on=FK, how="left").select(*FK, *old, *V14_MARKS).with_columns(pl.col(c).fill_null("false") for c in old)
    # capitalization by month of the market value: v14.1 (units) and v15
    month = f.select(pl.col("company_id"), _day("formation_date").alias("formation_date"), _day("market_value_date").str.slice(0, 7).alias("ano_mes"))

    def by_month(log: pl.DataFrame, label: str) -> pl.DataFrame:
        k = log.select("company_id", "ano_mes").unique()
        report[label] = _quarterly(k.join(month, on=["company_id", "ano_mes"], how="anti"))
        return month.join(k, on=["company_id", "ano_mes"], how="inner")
    units = by_month(_read_csv(sources.units).filter(pl.col("tipo") == "classes_pela_unit"), "unit_sem_linha")
    marks = _flag(marks, units, "capitalizacao_unit")
    marks = _flag(marks, units.filter(pl.col("company_id") == ALUPAR), "capitalizacao_unit_alupar")
    v15 = _read_csv(sources.capitalization_v15)
    for column, types in V15_TYPES.items():
        marks = _flag(marks, by_month(v15.filter(pl.col("tipo").is_in(types)), f"{column}_v15_sem_linha"), column)
    # v15.2: known revisions and the 2011 formations
    if revisions.select(FK).join(marks, on=FK, how="anti").height:
        raise ValueError("revisão conhecida fora da tabela de marcas")
    marks = _flag(marks, revisions, "revisao_conhecida_nao_usada").with_columns(
        pl.when(pl.col("formation_date").str.starts_with("2011")).then(pl.lit("true")).otherwise(pl.lit("false")).alias("formacao_2011"))
    # v15.3: capitalization by month of the formation
    v153 = _read_csv(sources.capitalization_v15_3)
    if set(v153["tipo"]) != {"escala_potencia_10"}:
        raise ValueError(f"tipo de correção inesperado na capitalização v15.3: {set(v153['tipo'])}")
    months = v153.select("company_id", "ano_mes").unique()
    formation_month = keys.with_columns(pl.col("formation_date").str.slice(0, 7).alias("ano_mes"))
    report["capitalizacao_v15_3_sem_linha"] = _quarterly(months.join(formation_month, on=["company_id", "ano_mes"], how="anti"))
    marks = _flag(marks, formation_month.join(months, on=["company_id", "ano_mes"], how="inner"), "capitalizacao_corrigida")
    # v16: Rumo Logística after the cancellation of its CVM registration
    marks = _flag(marks, keys.filter((pl.col("company_id") == RUMO) & (pl.col("formation_date") > RUMO_CANCELLATION)), "janela_apos_cancelamento_registro")
    # v17
    rows = f.select(pl.col("company_id"), _day("formation_date").alias("formation_date"), _day("reference_date").alias("reference_date"),
                    "beta_months_predecessor", "beta_months_previous_selection")
    levels = _read_csv(sources.cfo_levels)
    cap17 = _read_csv(sources.capitalization_v17).select(FK)
    conflicts = ttm_conflicts(trail) if conflicts is None else conflicts
    for name, (frame, on) in {"cfo_ponte_substituida": (levels.filter(pl.col("nivel") == "1"), PK), "cfo_ponte_na": (levels.filter(pl.col("nivel") == "2"), PK),
                              "ttm_rotas_divergentes": (conflicts, PK), "capitalizacao_v17_corrigida": (cap17, FK)}.items():
        k = frame.select(on).unique()
        if name != "ttm_rotas_divergentes":
            report[f"{name}_sem_linha"] = k.join(rows, on=on, how="anti").rows()
        marks = _flag(marks, rows.join(k, on=on, how="semi"), name)
    successors = _successors(sources.successions)
    report["sucessores"] = successors
    beta = (pl.col("beta_months_predecessor").fill_null(0) > 0) | (pl.col("beta_months_previous_selection").fill_null(0) > 0)
    marks = _flag(marks, rows.filter(pl.col("company_id").is_in(successors) & beta), "sucessao_v17")
    if sources.anchor is not None:
        live = pl.concat([_read_csv(p).select("company_id", "ano_mes") for p in sources.live_capitalization]) if sources.live_capitalization else pl.DataFrame(
            schema={"company_id": pl.String, "ano_mes": pl.String})
        marks = _flag(marks, by_month(live, "capitalizacao_viva_sem_linha"), "capitalizacao_viva_corrigida")
        anchor = pl.read_parquet(sources.anchor, columns=FK).select("company_id", _day("formation_date").alias("formation_date"))
        marks = _flag(marks, keys.join(anchor, on=FK, how="anti"), "curadoria_pendente")
    if sources.documents is not None:
        mixed = mixed_perimeter(trail)
        report["ttm_perimetro_misto_celulas"] = mixed.height
        marks = _flag(marks, rows.join(mixed.select(PK).unique(), on=PK, how="semi"), "ttm_perimetro_misto")
        marks = _flag(marks, noncalendar_fiscal_year(formation, sources.documents), "exercicio_nao_civil")
        broken = presentation_break(trail)
        report["ttm_quebra_apresentacao_celulas"] = broken.height
        marks = _flag(marks, rows.join(broken.select(PK).unique(), on=PK, how="semi"), "ttm_quebra_apresentacao")
    return marks.sort(FK), report
