"""Delivery of a new version of the wide accounting panel from a previous panel and the reintegrated runs, driven by a configuration.

Replaces the chain of per-version scripts data/exports/v10d_20261001/entregar.py -> v10f -> v10g -> v11 -> v11_2, which imported each
other with importlib and patched module globals (paths of the runs). The rules are the same, with every path passed explicitly:
- previous keys keep their rows; columns derived at delivery are rebuilt; new keys (new companies) get the observation columns of the
  run lineage and null external columns (instrument, liquidity and return are measured at formation);
- observation metadata and comparability policy refreshed from the PIT lineage (one value per key, else error);
- PIT panel with gap flags, restated panel, *_restated columns, ICPC 09 owners' profit and agreement, single-basis growth, fiscal
  columns (lease regime, adoption window) and hypothesis labels;
- lock against the previous panel: every column of the previous keys compared by company (allowed changes by company or none);
- gap lock against the previous gaps: only the new companies' keys, and internal-count increases up to their own internal gaps;
- coverage, PIT x restated comparison, ICPC 09 agreement, dictionary, guide, documented-export configuration and manifest.
Run: python -m marketdata release-panel <config.json> (see examples/release_panel_v11_2.json for the keys).
Optional v12 keys, absent by default (the v11.2 release is unchanged without them):
- ``dictionary_supplement``: CSV with the dictionary's columns appended to the previous dictionary (no variable may repeat);
- ``dictionary_texts``: {variable: {column: text}} replaces those columns of the dictionary for variables it already has;
- ``csv_outputs``: {"parquet_only": [table names]} writes those tables only in Parquet (e.g. the restated panel);
- ``allowed_columns``: {column: cause} changes of a column documented for every company (e.g. policy identifiers);
- ``renamed_keys``: [{"company_id", "from", "to", "motivo"}] previous keys whose reference date changed (documented), mapped before the
  locks;
- ``quality_gate``: runs marketdata.validation.research_gate on the delivery (``accounts``, ``controls`` optional; the PIT gap cells
  are passed), writes qualidade/ and fails on a ``falha`` or when a check listed in ``require_ok`` is not ``ok``; with
  ``scale_explanations`` (CSV with company_id, reference_date and explicacao), the suspected-scale check counts as ok when every
  flagged row, and only those, has an explanation.
Optional keys of the live releases, absent or empty by default (the delivery is then the same as without them):
- ``dropped_columns``: [column] columns of the previous panel the release no longer carries (e.g. ``ticker``, frozen since v12). They leave the
  previous panel before the base, the locks and the column check, the Painel sheet of the documented export and the dictionary (dicionario); a column
  the previous panel lacks is tolerated. The manifest lists them (``dropped_columns``), so mudancas_vs_<previous> has no INESPERADA row because of them;
- ``guide.replace_subjects``: {subject: text} replaces the text of those subjects of the previous guide (a subject it lacks is ignored).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, quarter_end
from marketdata.services.gap_diagnostics import panel_flags
from marketdata.services.panel_delivery import _derived_columns, build_panel, write_delivery
from marketdata.utils.code_identity import code_identity
from marketdata.utils.config_files import load_config_file
from marketdata.utils.files import compute_file_sha256

KEY = ["company_id", "reference_date"]
GROWTH = ["revenue", "ebit", "net_income_total", "cfo"]
RESTATED_VARS = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "net_income_owners_quarter", "cfo_quarter",
                 "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm",
                 "revenue_ttm_yoy", "ebit_ttm_yoy", "net_income_total_ttm_yoy", "cfo_ttm_yoy",
                 "revenue_ttm_yoy_panel", "ebit_ttm_yoy_panel", "net_income_total_ttm_yoy_panel", "cfo_ttm_yoy_panel",
                 "assets", "equity_total", "financial_debt_identified", "net_debt_identified", "net_debt_without_leases",
                 "lease_liabilities_identified", "ebitda_ttm", "ebitda_estimated_ttm", "ebitda_disclosed_ttm", "capex_ttm", "capex_extended_ttm", "fcf_ttm"]
RATIOS = {v for v in RESTATED_VARS if "yoy" in v}
OBSERVATION = ["knowledge_date", "observation_document", "document_type", "filing_version", "first_version_missing", "comparability_policy",
               "comparability_policy_version", "comparability_policy_sha256", "scope_policy_version", "scope_policy_sha256",
               "requested_consolidated", "source_consolidated", "scope_inherited", "scope_reason"]
DELIVERY_SUFFIXES = ("_restated", "__prior_restated", "__prior_restatement_pct", "__basis_alert", "__basis", "__fallback_reason", "__dda_scope",
                     "__intangible", "__extended_items", "__outside", "__source", "__concession_works")
REFRESHED = ["comparability_policy", "comparability_policy_version", "comparability_policy_sha256", "same_day_multiple_documents_alert"]
HYPOTHESIS_RULES = {
    "ebitda_ttm": ("dda_scope", "dva_dda_scope_confirmed_by_dfc_addback", "confirmado_pela_dfc", "validado"),
    "ebitda_quarter": ("dda_scope", "dva_dda_scope_confirmed_by_dfc_addback", "confirmado_pela_dfc", "validado"),
    "capex_ttm": ("intangible", "no_intangible_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
    "capex_quarter": ("intangible", "no_intangible_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
    "capex_extended_ttm": ("extended_items", "no_extended_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
    "lease_liabilities_identified": ("outside", "no_lease_line_outside_debt_in_document_assumed_zero", "zero_por_ausencia_de_linha", "reportado")}


def _save(folder: Path, name: str, frame: pl.DataFrame, parquet_only=()) -> None:
    """Parquet plus CSV (lists of strings joined by ';', other nested columns dropped), as every delivery since v10d; tables named in
    ``parquet_only`` (v12 ``csv_outputs``) get no CSV."""
    frame.write_parquet(folder / f"{name}.parquet", compression="zstd")
    if name in parquet_only:
        return
    flat = frame.with_columns([pl.col(c).list.join(";") for c, t in frame.schema.items() if t.is_nested() and t.inner == pl.String])
    flat.drop([c for c, t in flat.schema.items() if t.is_nested()]).write_csv(folder / f"{name}.csv")


save = _save


def agreement(icpc, owners):
    return (pl.when(icpc.is_null()).then(pl.lit("sem_icpc09")).when(owners.is_null()).then(pl.lit("sem_oficial"))
            .when((icpc - owners).abs() <= 4000).then(pl.lit("concorda")).otherwise(pl.lit("diverge")))


def delivery_column(c: str) -> bool:
    return (c.endswith(DELIVERY_SUFFIXES) or "icpc09" in c or "single_basis" in c
            or c in {"lease_regime", "growth_standard_adoption_alert"})


def late_refilings(documents: Path) -> list[str]:
    """Documents whose surviving version was filed after the document of the same type of the following year."""
    docs = pl.read_parquet(documents).select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String), "filing_date")
    prior = {d: quarter_end(d, -4) for d in docs["reference_date"].unique()}
    following = docs.select("company_id", "document_type", pl.col("reference_date").replace_strict(prior).alias("reference_date"),
                            pl.col("filing_date").alias("following_filing"))
    late = docs.join(following, on=["company_id", "document_type", "reference_date"]).filter(pl.col("filing_date") > pl.col("following_filing"))
    return sorted(set(late["document_key"]))


def fiscal_columns(panel: pl.DataFrame, documents: Path) -> pl.DataFrame:
    """lease_regime (CPC 06 R1 x IFRS 16) and the standards-adoption window for growth rates, by the company's fiscal year."""
    docs = pl.read_parquet(documents).filter(pl.col("document_type") == "DFP").select(
        "company_id", pl.col("reference_date").cast(pl.String).str.slice(5, 2).cast(pl.Int32).alias("m"))
    fye = docs.group_by("company_id").agg(pl.col("m").mode().first().alias("fye"))
    panel = panel.join(fye, on="company_id", how="left").with_columns(pl.col("fye").fill_null(12))

    def adoption(year):
        return pl.struct("fye").map_elements(lambda r: KnowledgeQuarters.fiscal_start(f"{year}-12-31", r["fye"])
                                             if KnowledgeQuarters.fiscal_start(f"{year}-12-31", r["fye"]) >= f"{year}-01-01"
                                             else KnowledgeQuarters.fiscal_start(f"{year + 1}-12-31", r["fye"]), return_dtype=pl.String)
    start = pl.struct("reference_date", "fye").map_elements(lambda r: KnowledgeQuarters.fiscal_start(r["reference_date"], r["fye"]), return_dtype=pl.String)
    back = {d: quarter_end(d, -8) for d in panel["reference_date"].unique()}
    panel = panel.with_columns(adoption(2018).alias("_d18"), adoption(2019).alias("_d19"), start.alias("_start"),
                               pl.col("reference_date").replace_strict(back).alias("_back"))
    window = lambda d: (pl.col(d) > pl.col("_back")) & (pl.col(d) <= pl.col("reference_date"))
    return panel.with_columns(
        pl.when(pl.col("_start") >= pl.col("_d19")).then(pl.lit("ifrs16_todos_arrendamentos")).otherwise(pl.lit("cpc06_r1_arrendamento_financeiro")).alias("lease_regime"),
        pl.concat_list([pl.when(window("_d18")).then(pl.lit("ifrs9_ifrs15")), pl.when(window("_d19")).then(pl.lit("ifrs16"))]).list.drop_nulls()
        .list.join(";").replace("", None).alias("growth_standard_adoption_alert")).drop("fye", "_d18", "_d19", "_start", "_back")


def hypothesis_labels(panel: pl.DataFrame, pit: Path) -> pl.DataFrame:
    """Per-cell labels of the declared hypotheses (EBITDA D&A scope, zero capex lines, leases outside debt), from the PIT lineage."""
    lineage = pl.scan_parquet(pit / "analytical_long.parquet").filter(pl.col("variable").is_in(list(HYPOTHESIS_RULES)) & pl.col("value").is_not_null()).select(
        KEY + ["variable", "hypotheses_json"]).collect(engine="streaming")
    for variable, (suffix, marker, yes, no) in HYPOTHESIS_RULES.items():
        part = lineage.filter(pl.col("variable") == variable).select(
            KEY + [pl.when(pl.col("hypotheses_json").str.contains(marker, literal=True)).then(pl.lit(yes)).otherwise(pl.lit(no)).alias(f"{variable}__{suffix}")])
        panel = panel.join(part, on=KEY, how="left", validate="1:1")
    return panel


def concession_works_labels(panel: pl.DataFrame, pit: Path) -> pl.DataFrame:
    """A marca da obra de concessão em ativo contratual (decisão do pesquisador de 09/12/2026; marketdata/analytics/concession_works.py), da
    linhagem PIT, nas colunas ``capex_ttm__concession_works`` e ``capex_quarter__concession_works``: ``inclui_obra_de_concessao`` quando o
    capex soma a linha de adição ao ativo contratual, ``obra_de_concessao_sem_prova`` quando o documento tem a linha e ela não pôde entrar (o
    capex ficou como estava; a causa está na linhagem) e ``sem_linha_de_obra`` nas outras células com valor. Rodada sem a regra não tem a
    marca na linhagem: o painel fica como está."""
    from marketdata.analytics.concession_works import HYPOTHESIS, NOT_COUNTED
    variables = ["capex_ttm", "capex_quarter"]
    lineage = pl.scan_parquet(pit / "analytical_long.parquet")
    lineage = lineage.filter(pl.col("variable").is_in(variables) & pl.col("value").is_not_null())
    counted = pl.col("hypotheses_json").str.contains(HYPOTHESIS, literal=True).fill_null(False)
    unproven = (pl.col("calculation_json").str.contains(NOT_COUNTED, literal=True).fill_null(False)
                if "calculation_json" in lineage.collect_schema().names() else pl.lit(False))
    part = lineage.select(KEY + ["variable", pl.when(counted).then(pl.lit("inclui_obra_de_concessao")).when(unproven).then(
        pl.lit("obra_de_concessao_sem_prova")).otherwise(pl.lit("sem_linha_de_obra")).alias("label")]).collect(engine="streaming")
    if (part["label"] == "sem_linha_de_obra").all():
        return panel
    for variable in variables:
        panel = panel.join(part.filter(pl.col("variable") == variable).select(KEY + [pl.col("label").alias(f"{variable}__concession_works")]),
                           on=KEY, how="left", validate="1:1")
    return panel


def last_resort_source(panel: pl.DataFrame, pit: Path) -> pl.DataFrame:
    """Per-cell source of ebitda_ttm and ebitda_estimated_ttm (calculado, divulgado, divulgado_sem_par or estimado), from the record
    ebitda_last_resort of the PIT lineage (dictionary key disclosed_ebitda_last_resort). Where the source is a disclosed value, the D&A scope
    label says so instead of 'validado'. Runs without the key carry no record, and a lineage without calculation_json has none to read: the panel
    stays as it is."""
    variables = ["ebitda_ttm", "ebitda_estimated_ttm"]
    lineage = pl.scan_parquet(pit / "analytical_long.parquet")
    if "calculation_json" not in lineage.collect_schema().names():
        return panel
    part = lineage.filter(pl.col("variable").is_in(variables) & pl.col("value").is_not_null()).select(
        KEY + ["variable", pl.col("calculation_json").str.json_path_match("$.ebitda_last_resort.source").alias("source")]).collect(engine="streaming")
    if part["source"].is_null().all():
        return panel
    for variable in variables:
        panel = panel.join(part.filter(pl.col("variable") == variable).select(KEY + [pl.col("source").alias(f"{variable}__source")]),
                           on=KEY, how="left", validate="1:1")
    if "ebitda_ttm__dda_scope" in panel.columns:
        panel = panel.with_columns(pl.when(pl.col("ebitda_ttm__source").str.starts_with("divulgado")).then(pl.col("ebitda_ttm__source"))
                                   .otherwise(pl.col("ebitda_ttm__dda_scope")).alias("ebitda_ttm__dda_scope"))
    return panel


def growth_columns(panel: pl.DataFrame, restated_wide: pl.DataFrame, restated: Path, documents: Path):
    """Revenue, EBIT, profit and CFO: single-basis growth, restated-basis alert and the restated prior year in the PIT panel."""
    prior = {d: quarter_end(d, -4) for d in panel["reference_date"].unique()}
    panel = panel.with_columns(pl.col("reference_date").replace_strict(prior).alias("_prior"))
    pit_prior = panel.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_pit_{v}") for v in GROWTH])
    restated_prior = restated_wide.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_restated_{v}") for v in GROWTH])
    panel = panel.join(pit_prior, on=["company_id", "_prior"], how="left", validate="m:1").join(
        restated_prior, on=["company_id", "_prior"], how="left", validate="m:1").with_columns(
        [pl.when(pl.col(f"{v}_ttm_yoy_panel").is_not_null() & pl.col(f"_restated_{v}").is_not_null() & pl.col(f"_pit_{v}").is_not_null())
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")).abs() > 4000).alias(f"{v}_ttm_yoy_panel__prior_restated") for v in GROWTH]).with_columns(
        [pl.when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") == False).then(0.0)  # noqa: E712 - polars expression
         .when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") & (pl.col(f"_pit_{v}") != 0))
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")) / pl.col(f"_pit_{v}").abs()).alias(f"{v}_ttm_yoy_panel__prior_restatement_pct") for v in GROWTH])
    late = late_refilings(documents)
    names = [f"{v}_ttm_yoy" for v in GROWTH] + [f"{v}_ttm_yoy_panel" for v in GROWTH]
    lineage = pl.scan_parquet(restated / "analytical_long.parquet").filter(pl.col("variable").is_in(names) & pl.col("value").is_not_null()).select(
        KEY + ["variable", "component_documents", "yoy_basis_alert"]).collect(engine="streaming")
    summary = []
    for v in GROWTH:
        restated_late = lineage.filter(pl.col("variable") == f"{v}_ttm_yoy").select(
            KEY + [pl.col("component_documents").list.eval(pl.element().is_in(late)).list.any().alias("_late")])
        alert = lineage.filter(pl.col("variable") == f"{v}_ttm_yoy_panel").select(
            KEY + [pl.col("yoy_basis_alert").list.join(";").replace("", None).alias(f"{v}_ttm_yoy_panel_restated__basis_alert")])
        panel = panel.join(restated_late, on=KEY, how="left", validate="1:1").join(alert, on=KEY, how="left", validate="1:1")
        rest, pit = pl.col(f"{v}_ttm_yoy_restated"), pl.col(f"{v}_ttm_yoy")
        late_conflict = pl.col("_late").fill_null(False) & (pit.is_null() | ((rest - pit).abs() > 1e-6))
        restated_ok, pit_ok = rest.is_not_null() & ~late_conflict, pit.is_not_null()
        column = f"{v}_ttm_yoy_single_basis"
        panel = panel.with_columns(
            pl.when(restated_ok).then(rest).when(pit_ok).then(pit).alias(column),
            pl.when(restated_ok).then(pl.lit("reapresentada")).when(pit_ok).then(pl.lit("original_no_corte")).alias(column + "__basis"),
            pl.when(restated_ok | ~pit_ok).then(None).when(rest.is_not_null()).then(pl.lit("reapresentacao_tardia_do_documento"))
            .otherwise(pl.lit("reapresentado_sem_base_verificada")).alias(column + "__fallback_reason")).drop("_late")
        summary.append(panel.group_by(pl.col(column + "__basis").alias("classe"), pl.col(column + "__fallback_reason").alias("detalhe")).len()
                       .with_columns(pl.lit(column).alias("variavel")))
        summary.append(panel.filter(pl.col(f"{v}_ttm_yoy_panel__prior_restated").is_not_null()).group_by(
            pl.col(f"{v}_ttm_yoy_panel__prior_restated").cast(pl.String).alias("classe")).len().with_columns(
            pl.lit(None, pl.String).alias("detalhe"), pl.lit(f"{v}_ttm_yoy_panel__prior_restated").alias("variavel")))
    panel = panel.drop([c for c in panel.columns if c.startswith("_")])
    return panel, pl.concat(summary, how="diagonal").select("variavel", "classe", "detalhe", "len").sort("variavel", "classe", "detalhe"), len(late)


def coverage(values: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    cov = values.join(panel.select(KEY + ["liquidity_95"]), on=KEY, validate="m:1")
    frames = []
    for label, f in [("Base completa", cov), ("Presença anterior de 95%", cov.filter(pl.col("liquidity_95")))]:
        frames.append(f.group_by("variable").agg(
            pl.len().alias("observations"), pl.col("value").count().alias("available"),
            pl.col("company_id").filter(pl.col("value").is_not_null()).n_unique().alias("companies_with_value"),
            (pl.col("value").is_not_null() & (pl.col("result_known_at_observation_cutoff") == True)).sum().alias("known_at_cutoff"),  # noqa: E712
        ).with_columns(pl.lit(label).alias("scenario")))
    return pl.concat(frames).sort("scenario", "variable")


def compare_restated(panel: pl.DataFrame, restated_cells: pl.DataFrame, pit_cells: pl.DataFrame, restated: Path):
    long = [panel.select(KEY + [pl.lit(v).alias("variable"), pl.col(v).alias("pit"), pl.col(v + "_restated").alias("restated")])
            for v in RESTATED_VARS if v in panel.columns and v + "_restated" in panel.columns]
    cmp = pl.concat(long).with_columns((pl.col("restated") - pl.col("pit")).alias("diferenca")).with_columns(
        pl.when(pl.col("pit").is_null() & pl.col("restated").is_null()).then(pl.lit("ambos_nulos"))
        .when(pl.col("pit").is_null()).then(pl.lit("so_reapresentado"))
        .when(pl.col("restated").is_null()).then(pl.lit("so_pit"))
        .when(pl.col("variable").is_in(sorted(RATIOS)) & ((pl.col("diferenca").abs() / pl.col("pit").abs().clip(lower_bound=1e-12)) <= 1e-9)).then(pl.lit("igual"))
        .when(~pl.col("variable").is_in(sorted(RATIOS)) & (pl.col("diferenca").abs() <= 4000)).then(pl.lit("igual"))
        .otherwise(pl.lit("reapresentado")).alias("classe"))
    lineage = pl.scan_parquet(restated / "analytical_long.parquet").filter(pl.col("variable").is_in(RESTATED_VARS)).select(
        KEY + ["variable", pl.col("result_available_from").alias("restated_available_from"), pl.col("component_documents").alias("restated_documents")]).collect(engine="streaming")
    cmp = cmp.join(lineage, on=KEY + ["variable"], how="left", validate="1:1")
    summary = cmp.group_by("variable").agg(
        *[(pl.col("classe") == c).sum().alias(c) for c in ["igual", "reapresentado", "so_pit", "so_reapresentado", "ambos_nulos"]],
        (pl.col("diferenca").abs() / pl.col("pit").abs()).filter(pl.col("classe") == "reapresentado").median().alias("mediana_diferenca_relativa")).sort("variable")
    internal = lambda c, n: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(n)
    available = lambda c, n: c.filter(pl.col("gap_state") == "available").group_by("variable").len(n)
    common = restated_cells.join(pit_cells.select("company_id", "reference_date", "variable"), on=["company_id", "reference_date", "variable"], how="semi")
    summary = summary.join(internal(pit_cells, "lacunas_internas_pit"), on="variable", how="left").join(
        internal(common, "lacunas_internas_reapresentado"), on="variable", how="left").join(
        available(pit_cells, "disponiveis_pit"), on="variable", how="left").join(available(common, "disponiveis_reapresentado"), on="variable", how="left")
    return cmp, summary


def new_rows(base: pl.DataFrame, wide: pl.DataFrame, selection: pl.DataFrame, pit: Path):
    """Rows of the keys the run adds: observation columns from the run lineage, names from the selection, external columns null."""
    keys = wide.select(KEY).join(base.select(KEY), on=KEY, how="anti")
    meta = (pl.scan_parquet(pit / "analytical_long.parquet").join(keys.lazy(), on=KEY, how="semi")
            .select(KEY + OBSERVATION + ["same_day_multiple_documents"]).collect(engine="streaming"))
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in OBSERVATION],
                                 pl.col("same_day_multiple_documents").fill_null(False).any().alias("same_day_multiple_documents_alert"))
    many = per.filter(pl.any_horizontal([pl.col(c).list.len() > 1 for c in OBSERVATION]))
    if many.height:
        raise ValueError(f"Metadados de observação divergentes em {many.height} chaves novas")
    per = per.with_columns([pl.col(c).list.first() for c in OBSERVATION])
    names = selection.select("company_id", "name")
    rows = keys.join(per, on=KEY, how="left", validate="1:1").join(names, on="company_id", how="left").with_columns(
        pl.lit(1, pl.UInt32).alias("metadata_alternatives"), pl.lit(True).alias("version_flag_known"),
        pl.col("first_version_missing").alias("first_version_missing_alert"),
        pl.when(pl.col("source_consolidated")).then(pl.lit("Consolidado")).otherwise(pl.lit("Individual herdado")).alias("source_scope_label"))
    if rows["knowledge_date"].null_count() or rows["name"].null_count():
        raise ValueError("Chave nova sem documento ou companhia")
    frame = rows.select([c for c in base.columns if c in rows.columns])
    missing = [c for c in base.columns if c not in frame.columns]
    frame = frame.with_columns([pl.lit(None, base.schema[c]).alias(c) for c in missing])
    return frame.select(base.columns).cast(base.schema), missing


def observation_columns(base: pl.DataFrame, pit: Path):
    """OBSERVATION columns of every key from the run lineage (one value per key), with the alerts derived from them."""
    columns = [c for c in OBSERVATION if c in base.columns]
    meta = pl.scan_parquet(pit / "analytical_long.parquet").select(KEY + OBSERVATION).collect(engine="streaming")
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in OBSERVATION])
    many = per.filter(pl.any_horizontal([pl.col(c).list.len() > 1 for c in OBSERVATION]))
    if many.height:
        raise ValueError(f"Metadados de observação divergentes em {many.height} chaves")
    per = per.with_columns([pl.col(c).list.first() for c in OBSERVATION]).with_columns(pl.col("reference_date").cast(base.schema["reference_date"]))
    derived = {"first_version_missing_alert": pl.col("first_version_missing"),
               "source_scope_label": pl.when(pl.col("source_consolidated")).then(pl.lit("Consolidado")).otherwise(pl.lit("Individual herdado"))}
    per = per.with_columns([e.alias(c) for c, e in derived.items() if c in base.columns])
    replaced = columns + [c for c in derived if c in base.columns]
    refreshed = base.drop(replaced).join(per.select(KEY + replaced), on=KEY, how="left", validate="1:1").select(base.columns).cast(base.schema)
    if refreshed["knowledge_date"].null_count():
        raise ValueError("Observação sem documento na linhagem")
    both = base.select(KEY + replaced).join(refreshed.select(KEY + replaced), on=KEY, suffix="_new")
    changed = {c: both.filter(pl.col(c).cast(pl.String).ne_missing(pl.col(c + "_new").cast(pl.String))).height for c in replaced}
    return refreshed, {c: n for c, n in changed.items() if n}


def refresh_observation_metadata(base: pl.DataFrame, pit: Path):
    """Policy and same-day alert of every observation, from the run lineage (one value per key)."""
    meta = (pl.scan_parquet(pit / "analytical_long.parquet").select(KEY + REFRESHED[:3] + ["same_day_multiple_documents"])
            .collect(engine="streaming"))
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in REFRESHED[:3]],
                                 pl.col("same_day_multiple_documents").fill_null(False).any().alias("same_day_multiple_documents_alert"))
    if per.filter(pl.any_horizontal([pl.col(c).list.len() != 1 for c in REFRESHED[:3]])).height:
        raise ValueError("Política de comparabilidade ausente ou divergente numa observação")
    per = per.with_columns([pl.col(c).list.first() for c in REFRESHED[:3]]).with_columns(pl.col("reference_date").cast(base.schema["reference_date"]))
    refreshed = base.drop(REFRESHED).join(per, on=KEY, how="left", validate="1:1").select(base.columns).cast(base.schema)
    if refreshed.select(REFRESHED[:3]).null_count().sum_horizontal().item():
        raise ValueError("Observação sem política na linhagem")
    both = base.select(KEY + REFRESHED).join(refreshed.select(KEY + REFRESHED), on=KEY, suffix="_new")
    changed = {c: both.filter(pl.col(c).cast(pl.String).ne_missing(pl.col(c + "_new").cast(pl.String))).height for c in REFRESHED}
    return refreshed, changed


def unlisted_new_keys(added: pl.DataFrame, new_ids: list[str], allowed: list[dict]) -> list[tuple]:
    """Keys the run adds for companies not flagged as new in the universe and absent from ``allowed`` (each entry: company_id,
    reference_date and the documented cause, e.g. a new annual statement of a non-calendar fiscal year)."""
    if any(not a.get("cause") for a in allowed):
        raise ValueError("allowed_new_keys sem causa")
    listed = {(a["company_id"], str(a["reference_date"])[:10]) for a in allowed}
    keys = added.filter(~pl.col("company_id").is_in(new_ids)).select(KEY).rows()
    return sorted((c, str(d)[:10]) for c, d in keys if (c, str(d)[:10]) not in listed)


def release_guide(previous: list[dict], guide_cfg: dict | None, **counts) -> list[dict]:
    """Reading guide of the release: the previous one without the subjects named in drop_subject_prefixes (the version-history
    entries of earlier deliveries), with the new entry first. ``replace_subjects`` ({subject: text}, optional) replaces the text of those subjects
    of the previous guide, in place (a subject the previous guide lacks is ignored)."""
    if not guide_cfg:
        return previous
    drop = tuple(guide_cfg.get("drop_subject_prefixes", []))
    replace = guide_cfg.get("replace_subjects") or {}
    kept = [g | {"orientacao": replace[g["assunto"]]} if g["assunto"] in replace else g for g in previous if not (drop and g["assunto"].startswith(drop))]
    return [{"assunto": guide_cfg["assunto"], "orientacao": guide_cfg["orientacao"].format(**counts)}] + kept


def compare_previous(old: pl.DataFrame, panel: pl.DataFrame, allowed: dict, allowed_columns: dict | None = None) -> pl.DataFrame:
    """Every column of the previous keys against the previous panel (exact; floats within 1e-9 relative), by company. ``allowed_columns``
    (v12) documents a change of a column in every company (e.g. the policy identifiers of a new policy version)."""
    allowed_columns = allowed_columns or {}
    common = panel.join(old.select(KEY), on=KEY, how="semi")
    if common.height != old.height:
        raise ValueError(f"chaves anteriores: {common.height} na nova, {old.height} na anterior")
    both = old.join(common.select(old.columns), on=KEY, suffix="__prev", validate="1:1")
    rows = []
    for c in old.columns:
        if c in KEY:
            continue
        a, b = pl.col(c), pl.col(c + "__prev")
        if old.schema[c].is_float():
            diff = (a.is_null() != b.is_null()) | ((a - b).abs() > 1e-9 * pl.max_horizontal(a.abs(), b.abs(), pl.lit(1.0)))
        elif old.schema[c].is_nested():
            diff = a.ne_missing(b)
        else:
            diff = a.cast(pl.String).ne_missing(b.cast(pl.String))
        for r in both.filter(diff).group_by("company_id").len().iter_rows(named=True):
            rows.append(dict(coluna=c, company_id=r["company_id"], linhas=r["len"],
                             causa=allowed_columns.get(c) or allowed.get(r["company_id"], "INESPERADA")))
    return pl.DataFrame(rows, schema={"coluna": pl.String, "company_id": pl.String, "linhas": pl.UInt32, "causa": pl.String})


def rename_previous_keys(previous: pl.DataFrame, renamed: list) -> pl.DataFrame:
    """v12 renamed_keys: each documented change of a previous key's reference date ({company_id, from, to}); the old key must exist
    once and the new one must not exist in the previous panel."""
    for r in renamed:
        hit = (pl.col("company_id") == r["company_id"]) & (pl.col("reference_date").cast(pl.String) == r["from"])
        if previous.filter(hit).height != 1 or previous.filter((pl.col("company_id") == r["company_id"])
                                                              & (pl.col("reference_date").cast(pl.String) == r["to"])).height:
            raise ValueError(f"chave renomeada ausente ou já existente no painel anterior: {r}")
        previous = previous.with_columns(pl.when(hit).then(pl.lit(r["to"]).cast(previous.schema["reference_date"]))
                                         .otherwise(pl.col("reference_date")).alias("reference_date")).sort(KEY)
    return previous


def scale_explanations(suspect: pl.DataFrame, notes: pl.DataFrame) -> dict:
    """v12 quality_gate.scale_explanations: suspected-scale rows of the delivery against the explanation file (KEY, explicacao)."""
    suspect, notes = suspect.select(KEY), notes.select(KEY + ["explicacao"])
    joined = suspect.join(notes, on=KEY, how="full", coalesce=True)
    return {"linhas": suspect.height, "sem_explicacao": joined.filter(pl.col("explicacao").is_null()).height,
            "explicadas_fora_do_portao": notes.join(suspect, on=KEY, how="anti").height,
            "por_explicacao": dict(notes.group_by("explicacao").len().sort("explicacao").iter_rows())}


def classify_gate(gate: pl.DataFrame, explained_ids: list, cells: pl.DataFrame) -> pl.DataFrame:
    """Gap lock: keys and gaps of the new companies (or with documented changes) are expected; a per-(variable, cause) increase
    of the internal-gap count is expected only up to those companies' internal gaps."""
    if not gate.height:
        return gate.with_columns(pl.lit(None, pl.String).alias("classe"))
    explained = (cells.filter(pl.col("company_id").is_in(explained_ids) & (pl.col("gap_state") == "internal"))
                 .group_by("variable", pl.col("primary_cause").alias("cause")).len("explained"))
    gate = gate.join(explained, on=["variable", "cause"], how="left").with_columns(pl.col("explained").fill_null(0))
    return gate.with_columns(
        pl.when(pl.col("company_id").is_in(explained_ids)).then(pl.lit("companhia_nova_ou_com_mudanca_documentada"))
        .when((pl.col("failure") == "internal_count_increased_for_cause") & ((pl.col("after") - pl.col("before")) <= pl.col("explained")))
        .then(pl.lit("contagem_por_causa_explicada"))
        .otherwise(pl.lit("inesperada")).alias("classe")).drop("explained")


def replace_texts(dictionary: pl.DataFrame, texts: dict) -> pl.DataFrame:
    """The dictionary with the ``texts`` ({variable: {column: text}}) in place of the previous ones, same rows and order; a variable or a column it lacks stops."""
    absent = sorted(set(texts) - set(dictionary["variable"].to_list()))
    unknown = sorted({c for fields in texts.values() for c in fields} - (set(dictionary.columns) - {"variable"}))
    if absent or unknown:
        raise ValueError(f"textos do dicionário para variável ({absent[:5]}) ou coluna ({unknown}) que ele não tem")
    rows = [row | texts.get(row["variable"], {}) for row in dictionary.iter_rows(named=True)]
    return pl.DataFrame(rows, schema=dictionary.schema)


def deliver(config_path) -> dict:
    """Build the delivery described by the configuration; returns the manifest. Fails on unexpected changes or gap-lock failures."""
    config_path = Path(config_path).resolve()
    cfg = load_config_file(config_path)
    at = lambda p: (config_path.parent / p).resolve()
    out = at(cfg["output"])
    out.mkdir(parents=True, exist_ok=True)
    runs = {k: at(v) for k, v in cfg["runs"].items()}
    pit, restated, pit_gaps, restated_gaps, icpc09 = runs["pit"], runs["restated"], runs["pit_gaps"], runs["restated_gaps"], runs["icpc09"]
    previous_dir = at(cfg["previous_delivery"])
    documents, selection_path, universe_path = at(cfg["documents"]), at(cfg["selection"]), at(cfg["universe"])
    labels = cfg["labels"]  # names of files, columns and groups of this release (e.g. previous "v11", current "v11_2")
    parquet_only = set((cfg.get("csv_outputs") or {}).get("parquet_only", []))
    save = lambda folder, name, frame: _save(folder, name, frame, parquet_only)
    prev, cur = labels["previous"], labels["current"]
    sel = pl.read_parquet(selection_path)
    universe = pl.read_parquet(universe_path)
    new_ids = sorted(universe.filter(pl.col(cfg["new_flag"]))["company_id"].to_list())
    allowed = cfg.get("allowed_changes", {})
    previous = pl.read_parquet(previous_dir / "painel_fundamentos.parquet")
    expected = cfg.get("expected_previous") or {}
    if expected and (previous.height != expected["rows"] or previous["company_id"].n_unique() != expected["companies"]):
        raise ValueError(f"painel anterior com {previous.height} linhas e {previous['company_id'].n_unique()} companhias; esperado {expected}")
    renamed = cfg.get("renamed_keys") or []
    previous = rename_previous_keys(previous, renamed)
    dropped = list(cfg.get("dropped_columns") or [])
    if set(dropped) & (set(KEY) | {"name", "knowledge_date"}):
        raise ValueError(f"dropped_columns não pode retirar chave, nome ou data de conhecimento: {sorted(set(dropped) & (set(KEY) | {'name', 'knowledge_date'}))}")
    removed = [c for c in dropped if c in previous.columns]
    previous = previous.drop(removed)
    wide = pl.read_parquet(pit / "analytical_wide.parquet")
    base = previous.select([c for c in previous.columns if c not in _derived_columns(previous) and not delivery_column(c)])
    lost = base.select(KEY).join(wide.select(KEY).with_columns(pl.col("reference_date").cast(base.schema["reference_date"])), on=KEY, how="anti")
    if lost.height:
        raise ValueError(f"chaves anteriores ausentes da rodada: {lost.head(5).rows()}")
    added, null_columns = new_rows(base.select([c for c in base.columns if c not in wide.columns or c in KEY]), wide, sel, pit)
    unexpected = unlisted_new_keys(added, new_ids, cfg.get("allowed_new_keys") or [])
    if unexpected:
        raise ValueError(f"chave nova de companhia que não está marcada como nova no universo nem em allowed_new_keys: {unexpected[:5]}")
    base = pl.concat([base.select(added.columns), added]).sort(KEY)
    base, observation_changed = observation_columns(base, pit)
    base, refreshed = refresh_observation_metadata(base, pit)
    pit_cells = pl.read_parquet(pit_gaps / "celulas.parquet")
    panel, late = build_panel(base, pit, pit_cells)
    if panel.height != previous.height + added.height:
        raise ValueError("número de linhas do painel diferente do esperado")
    restated_wide = pl.read_parquet(restated / "analytical_wide.parquet")
    restated_cells = pl.read_parquet(restated_gaps / "celulas.parquet")
    names = base.select("company_id", "name").unique("company_id")
    restated_panel = names.join(restated_wide, on="company_id", how="right").join(panel_flags(restated_cells), on=KEY, how="left").with_columns(
        pl.lit("as_restated").alias("vintage")).sort(KEY)
    save(out, "painel_reapresentado", restated_panel)
    extra = restated_wide.select(KEY + [pl.col(v).alias(v + "_restated") for v in RESTATED_VARS if v in restated_wide.columns])
    icpc = pl.read_parquet(icpc09 / "analytical_wide.parquet").select(KEY + [
        pl.col("net_income_total_quarter").alias("net_income_owners_icpc09_quarter"), pl.col("net_income_total_ttm").alias("net_income_owners_icpc09_ttm")])
    panel = panel.join(extra, on=KEY, how="left", validate="1:1").join(icpc, on=KEY, how="left", validate="1:1").with_columns(
        agreement(pl.col("net_income_owners_icpc09_quarter"), pl.col("net_income_owners_quarter")).alias("icpc09_agreement_quarter"),
        agreement(pl.col("net_income_owners_icpc09_ttm"), pl.col("net_income_owners_ttm")).alias("icpc09_agreement_ttm"))
    panel, growth_summary, late_count = growth_columns(panel, restated_wide, restated, documents)
    panel = concession_works_labels(last_resort_source(hypothesis_labels(fiscal_columns(panel, documents), pit), pit), pit)
    if not set(previous.columns) <= set(panel.columns):
        raise ValueError(f"colunas do painel anterior ausentes: {sorted(set(previous.columns) - set(panel.columns))}")
    panel = panel.select(previous.columns + [c for c in panel.columns if c not in previous.columns])
    if set(dropped) & set(panel.columns):
        raise ValueError(f"coluna retirada (dropped_columns) voltou ao painel: {sorted(set(dropped) & set(panel.columns))}")
    changes = compare_previous(previous, panel, allowed, cfg.get("allowed_columns"))
    save(out, f"mudancas_vs_{prev}", changes.sort("causa", "coluna", "company_id"))
    unexpected_changes = changes.filter(pl.col("causa") == "INESPERADA")
    hashes = write_delivery(panel, out)
    save(out, "disponibilidade_temporal", late)
    values = pl.scan_parquet(pit / "analytical_long.parquet").select(KEY + ["variable", "value", "result_known_at_observation_cutoff"]).collect(engine="streaming")
    cov = coverage(values, panel)
    save(out, "cobertura_variavel", cov)
    group = pl.when(pl.col("company_id").is_in(new_ids)).then(pl.lit(labels["new_group"])).otherwise(pl.lit(labels["previous_group"]))
    cov_groups = (values.with_columns(group.alias("grupo")).group_by("variable", "grupo").agg(
        pl.len().alias("observacoes"), pl.col("value").count().alias("disponiveis"))
        .with_columns((pl.col("disponiveis") / pl.col("observacoes")).alias("fracao")).sort("variable", "grupo"))
    save(out, f"cobertura_nova_vs_{prev}", cov_groups)
    prevcov = pl.read_parquet(previous_dir / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10g"))
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    previous_cells = pl.read_parquet(at(cfg["previous_gap_cells"]))
    comp = cov.join(prevcov, on=["variable", "scenario"], how="left").with_columns((pl.col("available") - pl.col("available_v10g")).alias(f"ganho_sobre_{prev}")).join(
        internal(previous_cells, f"lacunas_internas_{prev}").join(internal(pit_cells, f"lacunas_internas_{cur}"), on="variable", how="full", coalesce=True),
        on="variable", how="left")
    save(out, f"comparacao_{prev}", comp.sort("scenario", "variable"))
    save(out, "lacunas_taxonomia", pl.read_parquet(pit_gaps / "taxonomia.parquet"))
    save(out, "lacunas_internas", pit_cells.filter(pl.col("gap_state") == "internal"))
    gate = classify_gate(pl.read_parquet(pit_gaps / "trava.parquet"), sorted(set(new_ids) | set(allowed)), pit_cells)
    save(out, f"trava_vs_{prev}", gate)
    unexpected = gate.filter(pl.col("classe") == "inesperada")
    cmp, summary = compare_restated(panel, restated_cells, pit_cells, restated)
    save(out, "pit_vs_reapresentado", cmp)
    save(out, "pit_vs_reapresentado_resumo", summary)
    icpc_summary = pl.concat([panel.group_by(pl.col(f"icpc09_agreement_{w}").alias("classe")).len().with_columns(pl.lit(label).alias("janela"))
                              for w, label in [("quarter", "trimestre"), ("ttm", "ttm")]]).sort("janela", "classe")  # group_by has no row order
    save(out, "icpc09_concordancia", icpc_summary)
    save(out, "crescimento_base_unica_resumo", growth_summary)
    dictionary = pl.read_parquet(previous_dir / "dicionario.parquet")
    if cfg.get("dictionary_supplement"):
        supplement = pl.read_csv(at(cfg["dictionary_supplement"]), infer_schema_length=0).select(dictionary.columns).cast(dictionary.schema)
        repeated = sorted(set(supplement["variable"].to_list()) & set(dictionary["variable"].to_list()))
        if repeated or supplement["variable"].is_duplicated().any():
            raise ValueError(f"suplemento do dicionário com variável repetida: {repeated[:5]}")
        dictionary = pl.concat([dictionary, supplement])
    if cfg.get("dictionary_texts"):
        dictionary = replace_texts(dictionary, cfg["dictionary_texts"])
    dictionary_dropped = []
    if dropped:  # the dictionary describes the delivered columns: a dropped column leaves it too
        dictionary_dropped = sorted(set(dictionary.filter(pl.col("variable").is_in(dropped))["variable"].to_list()))
        dictionary = dictionary.filter(~pl.col("variable").is_in(dropped))
    save(out, "dicionario", dictionary)
    guide = release_guide(json.loads((previous_dir / "orientacoes.json").read_text(encoding="utf8")), cfg.get("guide"),
                          new_rows=added.height, rows=panel.height, companies=panel["company_id"].n_unique())
    (out / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    export = json.loads((previous_dir / "exportacao_documentada.json").read_text(encoding="utf8"))
    export["workbook"] = cfg["workbook"]
    for sheet in export["sheets"]:
        if sheet["name"] == "Comparação":
            sheet["source"] = f"comparacao_{prev}.parquet"
            sheet["columns"] = [{"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
                                {"field": "available_v10g", "label": f"Disponíveis {labels['previous_text']}", "format": "0", "width": 15},
                                {"field": "available", "label": f"Disponíveis {labels['current_text']}", "format": "0", "width": 15},
                                {"field": f"ganho_sobre_{prev}", "label": f"Ganho sobre {labels['previous_text']}", "format": "0", "width": 15},
                                {"field": f"lacunas_internas_{prev}", "label": f"Lacunas internas {labels['previous_text']}", "format": "0", "width": 19},
                                {"field": f"lacunas_internas_{cur}", "label": f"Lacunas internas {labels['current_text']}", "format": "0", "width": 19}]
        if sheet["name"] == "Empresas":
            sheet["source"] = cfg["companies_sheet"]
        if sheet["name"] == "Painel" and dropped:
            sheet["columns"] = [c for c in sheet["columns"] if c["field"] not in dropped]
        if sheet["name"] == "PIT x reapresentado":
            sheet["columns"] = [{"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
                                for c in summary.columns]
    missing = [c["field"] for s in export["sheets"] if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    if missing:
        raise ValueError(f"colunas da aba Painel ausentes do painel: {missing}")
    (out / "exportacao_documentada.json").write_text(json.dumps(export, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": cfg["release"], "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "companies": panel["company_id"].n_unique(),
                "columns": panel.width, "new_companies": len(new_ids), "new_companies_with_rows": added["company_id"].n_unique(),
                "new_rows": added.height, "new_rows_by_year": added.group_by(pl.col("reference_date").cast(pl.String).str.slice(0, 4).alias("year")).len().sort("year").to_dicts(),
                "new_rows_null_external_columns": null_columns, "restated_rows": restated_panel.height, "late_refiled_documents": late_count,
                "observation_columns_refreshed_from_lineage": observation_changed, "observation_metadata_refreshed_from_lineage": refreshed,
                "previous_keys_changed": changes.group_by("causa").agg(pl.col("linhas").sum(), pl.col("company_id").n_unique().alias("companhias"),
                                                                       pl.col("coluna").n_unique().alias("colunas")).sort("causa").to_dicts(),
                "companies_with_documented_changes": sorted(set(changes["company_id"].to_list())), "unexpected_changes": unexpected_changes.to_dicts(),
                "inputs": {"previous_panel": compute_file_sha256(previous_dir / "painel_fundamentos.parquet"), "pit_manifest": compute_file_sha256(pit / "manifest.json"),
                           "restated_manifest": compute_file_sha256(restated / "manifest.json"), "icpc09_manifest": compute_file_sha256(icpc09 / "regeneration_manifest.json"),
                           "lacunas_pit": compute_file_sha256(pit_gaps / "celulas.parquet"), "lacunas_reapresentado": compute_file_sha256(restated_gaps / "celulas.parquet"),
                           "documents": compute_file_sha256(documents), "selection": compute_file_sha256(selection_path)},
                "renamed_previous_keys": renamed,
                "runs": {k: str(v) for k, v in runs.items()}, "config": cfg, "code": code_identity("marketdata.services.panel_release"),
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(out.glob("*.parquet"))}},
                "internal_gaps": {prev: previous_cells.filter(pl.col("gap_state") == "internal").height,
                                  cur: pit_cells.filter(pl.col("gap_state") == "internal").height,
                                  f"{cur}_nova": pit_cells.filter(pl.col("company_id").is_in(new_ids) & (pl.col("gap_state") == "internal")).height,
                                  f"{cur}_unmapped": pit_cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure", "classe").len().sort("failure", "classe").to_dicts() if gate.height else []}
    if dropped:
        manifest["dropped_columns"] = {"colunas": dropped, "retiradas_do_anterior": removed, "ausentes_do_anterior": [c for c in dropped if c not in removed],
                                       "retiradas_do_dicionario": dictionary_dropped}
    gate_cfg = cfg.get("quality_gate")
    if gate_cfg is not None:
        from marketdata.validation.research_gate import run as run_gate
        quality = run_gate(panel=out, output=out / "qualidade", accounts=at(gate_cfg["accounts"]) if gate_cfg.get("accounts") else None,
                           controls=at(gate_cfg["controls"]) if gate_cfg.get("controls") else None, gaps=pit_gaps / "celulas.parquet")
        situations = {c["checagem"]: c["situacao"] for c in quality["checagens"]["painel"]}
        scale_explained = None
        if gate_cfg.get("scale_explanations"):
            # every suspected-scale row of this delivery must carry a documented explanation (and the list must be exactly those rows)
            scale_explained = scale_explanations(pl.read_parquet(out / "qualidade" / "painel_escala_suspeita.parquet"),
                                                 pl.read_csv(at(gate_cfg["scale_explanations"]), infer_schema_length=0))
            if not scale_explained["sem_explicacao"] and not scale_explained["explicadas_fora_do_portao"]:
                situations["escala_suspeita"] = "ok"
        not_ok = [c for c in gate_cfg.get("require_ok", []) if situations.get(c) != "ok"]
        manifest["quality_gate"] = {"situacao": quality["situacao"], "falhas": quality["falhas"], "alertas": quality["alertas"],
                                    "require_ok": gate_cfg.get("require_ok", []), "require_ok_not_ok": not_ok,
                                    "scale_explanations": scale_explained}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    if gate_cfg is not None and (manifest["quality_gate"]["falhas"] or manifest["quality_gate"]["require_ok_not_ok"]):
        raise ValueError(f"portão de qualidade do painel: falhas {manifest['quality_gate']['falhas']}, "
                         f"checagens exigidas sem ok {manifest['quality_gate']['require_ok_not_ok']} (ver qualidade/qualidade.json)")
    if unexpected_changes.height:
        raise ValueError(f"colunas das chaves anteriores mudaram sem causa permitida: ver mudancas_vs_{prev}")
    if unexpected.height:
        raise ValueError(f"falhas inesperadas na trava das lacunas: {unexpected.group_by('failure').len().to_dicts()}")
    return manifest


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    manifest = deliver(parser.parse_args(argv).config)
    print(json.dumps({k: manifest[k] for k in ["rows", "companies", "new_rows", "new_companies_with_rows", "previous_keys_changed",
                                               "unexpected_changes", "internal_gaps", "gate_failures"]}, ensure_ascii=False, default=str)[:4000])


if __name__ == "__main__":
    main()
