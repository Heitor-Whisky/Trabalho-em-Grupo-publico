"""Entrega v10f: painel v10d estendido com o ITR 2026 (rodadas PIT, reapresentada e ICPC 09 da v10f).

Executar da raiz: python data/exports/v10f_20261002/entregar.py
Não recalcula fórmulas: lê os runs reintegrados e os diagnósticos de lacunas da v10f
(data/audits/v10f_20261002). Mesmo procedimento da entrega v10d, com três diferenças:
- chaves novas (referências de 2026): as colunas externas vêm da linhagem da própria rodada
  (documento, data de conhecimento, versão, escopo, política) e as de instrumento/liquidez
  da v4 e de retorno ficam nulas (a liquidez e o retorno são medidos na formação v6+);
- conferência: todas as variáveis numéricas PIT das 14.106 chaves anteriores são idênticas à
  v10d (assert); as reapresentadas e as que dependem delas podem mudar e são contadas;
- trava das lacunas contra a v10d: as falhas esperadas (chaves novas e fins de série que viram
  lacuna interna porque 2026 chegou depois) são separadas das inesperadas (assert de zero);
- metadados da observação que a linhagem da rodada registra (política de comparabilidade e alerta de
  documentos no mesmo dia) são relidos dela para todas as chaves: na v10d eles vinham congelados de
  entregas anteriores e a versão da política estava desatualizada desde a v10a. `cutoff` (data de corte
  da liquidez da v4) fica vazio nas linhas de 2026, como as demais colunas de liquidez.
"""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path

import polars as pl

from marketdata.services.gap_diagnostics import panel_flags
from marketdata.services.panel_delivery import _derived_columns, build_panel, write_delivery
from marketdata.utils.files import compute_file_sha256

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
V10D = ROOT / "data/exports/v10d_20261001"
AUDIT = ROOT / "data/audits/v10f_20261002"
PIT, RESTATED = AUDIT / "pit_completo2/reintegrado", AUDIT / "restated_completo2/reintegrado"
PIT_GAPS, RESTATED_GAPS = AUDIT / "pit_completo2/lacunas_final", AUDIT / "restated_completo2/lacunas"
ICPC09 = AUDIT / "icpc09_completo2/regeneracao"
DOCS = AUDIT / "documents_v10f.parquet"
KEY = ["company_id", "reference_date"]
OLD_ROWS = 14106
# Observation metadata carried by every lineage row of the run (one value per observation).
OBSERVATION = ["knowledge_date", "observation_document", "document_type", "filing_version", "first_version_missing", "comparability_policy",
               "comparability_policy_version", "comparability_policy_sha256", "scope_policy_version", "scope_policy_sha256",
               "requested_consolidated", "source_consolidated", "scope_inherited", "scope_reason"]
DELIVERY_SUFFIXES = ("_restated", "__prior_restated", "__prior_restatement_pct", "__basis_alert", "__basis", "__fallback_reason", "__dda_scope",
                     "__intangible", "__extended_items", "__outside")


def v10d_module():
    """Helpers of the v10d delivery, pointed at the v10f runs (same rules, no copy of the code)."""
    spec = importlib.util.spec_from_file_location("entrega_v10d", V10D / "entregar.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.O, module.PIT, module.RESTATED, module.DOCS = O, PIT, RESTATED, DOCS
    return module


def delivery_column(c):
    return (c.endswith(DELIVERY_SUFFIXES) or "icpc09" in c or "single_basis" in c
            or c in {"lease_regime", "growth_standard_adoption_alert"})


def new_rows(base, wide):
    """Rows of the keys the run adds (2026): external columns from the run lineage."""
    keys = wide.select(KEY).join(base.select(KEY), on=KEY, how="anti")
    meta = (pl.scan_parquet(PIT / "analytical_long.parquet").join(keys.lazy(), on=KEY, how="semi")
            .select(KEY + OBSERVATION + ["same_day_multiple_documents"]).collect(engine="streaming"))
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in OBSERVATION],
                                 pl.col("same_day_multiple_documents").fill_null(False).any().alias("same_day_multiple_documents_alert"))
    many = per.filter(pl.any_horizontal([pl.col(c).list.len() > 1 for c in OBSERVATION]))
    if many.height:
        raise ValueError(f"Metadados de observação divergentes em {many.height} chaves novas")
    per = per.with_columns([pl.col(c).list.first() for c in OBSERVATION])
    names = base.select("company_id", "name").unique("company_id")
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


REFRESHED = ["comparability_policy", "comparability_policy_version", "comparability_policy_sha256", "same_day_multiple_documents_alert"]


def refresh_observation_metadata(base):
    """Policy and same-day alert of every observation, from the run lineage (one value per key)."""
    meta = (pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + REFRESHED[:3] + ["same_day_multiple_documents"])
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


def classify_gate(gate):
    """Expected gate failures of an extension: new keys, and trailing gaps that 2026 values
    turn into internal gaps (the series now resumes after them). A per-cause increase of the
    internal count is expected only up to the internal cells those two explain."""
    if not gate.height:
        return gate.with_columns(pl.lit(None, pl.String).alias("classe"))
    new_key = pl.col("reference_date").cast(pl.String) >= "2026-01-01"
    gate = gate.with_columns(
        pl.when((pl.col("failure") == "key_universe_changed") & new_key).then(pl.lit("chave_nova_2026"))
        .when((pl.col("failure") == "became_internal_without_reclassification") & (pl.col("before_state") == "trailing")).then(pl.lit("fim_de_serie_virou_interna"))
        .when(pl.col("failure") == "internal_count_increased_for_cause").then(pl.lit("contagem_por_causa"))
        .otherwise(pl.lit("inesperada")).alias("classe"))
    explained = (gate.filter(pl.col("classe").is_in(["chave_nova_2026", "fim_de_serie_virou_interna"]) & (pl.col("gap_state") == "internal"))
                 .unique(["company_id", "reference_date", "variable"]).group_by("variable", pl.col("primary_cause").alias("cause")).len("explained"))
    gate = gate.join(explained, on=["variable", "cause"], how="left").with_columns(pl.col("explained").fill_null(0))
    return gate.with_columns(pl.when((pl.col("classe") == "contagem_por_causa") & ((pl.col("after") - pl.col("before")) > pl.col("explained")))
                             .then(pl.lit("inesperada")).otherwise(pl.col("classe")).alias("classe")).drop("explained")


def main():
    m = v10d_module()
    v10d = pl.read_parquet(V10D / "painel_fundamentos.parquet")
    assert v10d.height == OLD_ROWS
    wide = pl.read_parquet(PIT / "analytical_wide.parquet")
    base = v10d.select([c for c in v10d.columns if c not in _derived_columns(v10d) and not delivery_column(c)])
    added, null_columns = new_rows(base.select([c for c in base.columns if c not in wide.columns or c in KEY]), wide)
    base = pl.concat([base.select(added.columns), added]).sort(KEY)
    base, refreshed = refresh_observation_metadata(base)
    pit_cells = pl.read_parquet(PIT_GAPS / "celulas.parquet")
    panel, late = build_panel(base, PIT, pit_cells)
    assert panel.height == OLD_ROWS + added.height and panel["company_id"].n_unique() == 277
    # PIT values of the previous keys: identical to v10d.
    old_keys = v10d.select(KEY)
    numeric = [c for c in v10d.columns if c in panel.columns and v10d.schema[c].is_numeric() and "__" not in c
               and c not in {"core_internal_gap_count"} and not delivery_column(c)]
    joined = v10d.select(KEY + numeric).join(panel.join(old_keys, on=KEY, how="semi").select(KEY + numeric), on=KEY, suffix="_v10f", validate="1:1")
    drift = {c: joined.filter((pl.col(c).is_null() != pl.col(c + "_v10f").is_null()) | ((pl.col(c) - pl.col(c + "_v10f")).abs() > 1e-6)).height for c in numeric}
    drift = {c: n for c, n in drift.items() if n}
    assert not drift, f"Variáveis PIT das chaves anteriores alteradas: {drift}"
    restated_wide = pl.read_parquet(RESTATED / "analytical_wide.parquet")
    restated_cells = pl.read_parquet(RESTATED_GAPS / "celulas.parquet")
    names = base.select("company_id", "name").unique("company_id")
    restated_panel = names.join(restated_wide, on="company_id", how="right").join(panel_flags(restated_cells), on=KEY, how="left").with_columns(
        pl.lit("as_restated").alias("vintage")).sort(KEY)
    m.save("painel_reapresentado", restated_panel)
    extra = restated_wide.select(KEY + [pl.col(v).alias(v + "_restated") for v in m.RESTATED_VARS if v in restated_wide.columns])
    icpc = pl.read_parquet(ICPC09 / "analytical_wide.parquet").select(KEY + [
        pl.col("net_income_total_quarter").alias("net_income_owners_icpc09_quarter"), pl.col("net_income_total_ttm").alias("net_income_owners_icpc09_ttm")])
    panel = panel.join(extra, on=KEY, how="left", validate="1:1").join(icpc, on=KEY, how="left", validate="1:1").with_columns(
        m.agreement(pl.col("net_income_owners_icpc09_quarter"), pl.col("net_income_owners_quarter")).alias("icpc09_agreement_quarter"),
        m.agreement(pl.col("net_income_owners_icpc09_ttm"), pl.col("net_income_owners_ttm")).alias("icpc09_agreement_ttm"))
    panel, growth_summary, late_count = m.growth_columns(panel, restated_wide)
    panel = m.hypothesis_labels(m.fiscal_columns(panel))
    assert panel.height == OLD_ROWS + added.height
    assert set(v10d.columns) <= set(panel.columns), sorted(set(v10d.columns) - set(panel.columns))
    panel = panel.select(v10d.columns + [c for c in panel.columns if c not in v10d.columns])
    # Delivery columns that may change on previous keys (restated and what depends on it): counted.
    changed = []
    for c in [c for c in v10d.columns if delivery_column(c)]:
        both = v10d.select(KEY + [c]).join(panel.select(KEY + [c]), on=KEY, suffix="_v10f")
        if v10d.schema[c].is_numeric():
            diff = (pl.col(c).is_null() != pl.col(c + "_v10f").is_null()) | ((pl.col(c) - pl.col(c + "_v10f")).abs() > 1e-6)
        else:
            diff = pl.col(c).cast(pl.String).ne_missing(pl.col(c + "_v10f").cast(pl.String))
        n = both.filter(diff).height
        if n:
            changed.append({"column": c, "changed_previous_keys": n,
                            "by_reference_year": both.filter(diff).group_by(pl.col("reference_date").str.slice(0, 4).alias("year")).len().sort("year").to_dicts()})
    hashes = write_delivery(panel, O)
    m.save("disponibilidade_temporal", late)
    values = pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + ["variable", "value", "result_known_at_observation_cutoff"]).collect(engine="streaming")
    cov = m.coverage(values, panel)
    m.save("cobertura_variavel", cov)
    cov26 = (values.filter(pl.col("reference_date").cast(pl.String) >= "2026-01-01").group_by("variable").agg(
        pl.len().alias("observations_2026"), pl.col("value").count().alias("available_2026"),
        pl.col("company_id").filter(pl.col("value").is_not_null()).n_unique().alias("companies_2026")).sort("variable"))
    prior = (values.filter(pl.col("reference_date").cast(pl.String).is_between(pl.lit("2025-01-01"), pl.lit("2025-12-31"))).group_by("variable").agg(
        pl.col("value").count().alias("available_2025")))
    m.save("cobertura_2026", cov26.join(prior, on="variable", how="left").with_columns(
        (pl.col("available_2026") / pl.col("observations_2026")).alias("share_2026")))
    v10dcov = pl.read_parquet(V10D / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10d"))
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    v10d_cells = pl.read_parquet(ROOT / "data/audits/v10d_20261001/pit_completo/lacunas_final/celulas.parquet")
    comp = cov.join(v10dcov, on=["variable", "scenario"], how="left").with_columns((pl.col("available") - pl.col("available_v10d")).alias("ganho_sobre_v10d")).join(
        internal(v10d_cells, "lacunas_internas_v10d").join(internal(pit_cells, "lacunas_internas_v10f"), on="variable", how="full", coalesce=True),
        on="variable", how="left")
    m.save("comparacao_v10d", comp.sort("scenario", "variable"))
    m.save("lacunas_taxonomia", pl.read_parquet(PIT_GAPS / "taxonomia.parquet"))
    m.save("lacunas_internas", pit_cells.filter(pl.col("gap_state") == "internal"))
    gate = classify_gate(pl.read_parquet(PIT_GAPS / "trava.parquet"))
    m.save("trava_vs_v10d", gate)
    unexpected = gate.filter(pl.col("classe") == "inesperada")
    cmp, summary = m.compare_restated(panel, restated_cells, pit_cells)
    m.save("pit_vs_reapresentado", cmp)
    m.save("pit_vs_reapresentado_resumo", summary)
    icpc_summary = pl.concat([panel.group_by(pl.col(f"icpc09_agreement_{w}").alias("classe")).len().with_columns(pl.lit(label).alias("janela"))
                              for w, label in [("quarter", "trimestre"), ("ttm", "ttm")]])
    m.save("icpc09_concordancia", icpc_summary)
    m.save("crescimento_base_unica_resumo", growth_summary)
    dic = pl.read_parquet(V10D / "dicionario.parquet")
    m.save("dicionario", dic)
    guide = json.loads((V10D / "orientacoes.json").read_text(encoding="utf8"))
    guide[:0] = [{"assunto": "O que muda na v10f", "orientacao":
                  f"A v10d com o ITR 2026 (dados abertos da CVM de 02/10/2026): {added.height} observações novas de 2026 nas mesmas 277 companhias, "
                  f"{panel.height} no total. Os valores PIT das 14.106 observações anteriores são idênticos à v10d. Nas linhas de 2026, as colunas de "
                  "instrumento e liquidez da v4 e as de retorno ficam vazias: a liquidez e o retorno são medidos na formação (datas comuns). "
                  "As colunas reapresentadas (*_restated) podem mudar em 2025, porque o ITR 2026 republica trimestres de 2025."}]
    (O / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    cfg = json.loads((V10D / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx"
    for sheet in cfg["sheets"]:
        if sheet["name"] == "Comparação":
            sheet["source"] = "comparacao_v10d.parquet"
            sheet["columns"] = [{"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
                                {"field": "available_v10d", "label": "Disponíveis v10d", "format": "0", "width": 15}, {"field": "available", "label": "Disponíveis v10f", "format": "0", "width": 15},
                                {"field": "ganho_sobre_v10d", "label": "Ganho sobre v10d", "format": "0", "width": 15},
                                {"field": "lacunas_internas_v10d", "label": "Lacunas internas v10d", "format": "0", "width": 19},
                                {"field": "lacunas_internas_v10f", "label": "Lacunas internas v10f", "format": "0", "width": 19}]
        if sheet["name"] == "PIT x reapresentado":
            sheet["columns"] = [{"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
                                for c in summary.columns]
    missing = [c["field"] for s in cfg["sheets"] if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    assert not missing, missing
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v10f", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "companies": panel["company_id"].n_unique(),
                "columns": panel.width, "new_rows_2026": added.height,
                "new_rows_by_reference": added.group_by("reference_date").len().sort("reference_date").to_dicts(),
                "new_rows_null_external_columns": null_columns, "restated_rows": restated_panel.height, "late_refiled_documents": late_count,
                "previous_keys_pit_identical_to_v10d": True, "delivery_columns_changed_on_previous_keys": changed,
                "observation_metadata_refreshed_from_lineage": refreshed,
                "inputs": {"painel_v10d": compute_file_sha256(V10D / "painel_fundamentos.parquet"), "pit_manifest": compute_file_sha256(PIT / "manifest.json"),
                           "restated_manifest": compute_file_sha256(RESTATED / "manifest.json"), "icpc09_manifest": compute_file_sha256(ICPC09 / "regeneration_manifest.json"),
                           "lacunas_pit": compute_file_sha256(PIT_GAPS / "celulas.parquet"), "lacunas_reapresentado": compute_file_sha256(RESTATED_GAPS / "celulas.parquet"),
                           "documents": compute_file_sha256(DOCS)},
                "code": {p: compute_file_sha256(ROOT / p) for p in ["marketdata/services/panel_delivery.py", "marketdata/services/gap_diagnostics.py",
                                                                    "data/exports/v10d_20261001/entregar.py", str(Path(__file__).relative_to(ROOT))]},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}},
                "internal_gaps": {"v10d": v10d_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10f": pit_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10f_previous_keys": pit_cells.join(old_keys, on=KEY, how="semi").filter(pl.col("gap_state") == "internal").height,
                                  "v10f_unmapped": pit_cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure", "classe").len().sort("failure", "classe").to_dicts() if gate.height else []}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    with pl.Config(tbl_rows=80, tbl_width_chars=220):
        print(json.dumps({k: manifest[k] for k in ["rows", "new_rows_2026", "new_rows_by_reference", "internal_gaps", "gate_failures"]}, ensure_ascii=False, default=str))
        print("colunas de entrega alteradas nas chaves anteriores:", [(x["column"], x["changed_previous_keys"]) for x in changed])
        print(cov26.filter(pl.col("variable").is_in(["revenue_ttm", "net_income_total_ttm", "assets", "equity_total", "cfo_ttm", "financial_debt_identified",
                                                     "revenue_ytd_yoy_same_doc", "roa_ttm", "cfo_assets_ttm", "asset_turnover_ttm", "cash", "capex_ttm", "ebitda_ttm"])))
    assert unexpected.height == 0, f"Falhas inesperadas na trava das lacunas: {unexpected.group_by('failure').len().to_dicts()}"


if __name__ == "__main__":
    main()
