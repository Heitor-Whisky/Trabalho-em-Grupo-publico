"""Entrega v10g: painel v10f mais as 58 companhias recuperadas na round14 (rodadas PIT, reapresentada e ICPC 09 das 335).

Executar da raiz: python data/exports/v10g_20261003/entregar.py
Não recalcula fórmulas: lê as rodadas reintegradas e os diagnósticos de lacunas da v10g (pastas registradas como "v10g"
em data/audits/desempenho_20261003/locais.json, fora do OneDrive). Mesmo procedimento da entrega v10f
(data/exports/v10f_20261002/entregar.py, cujas funções são reaproveitadas), com estas diferenças:
- as chaves novas são todas as das 58 recuperadas: as colunas externas vêm da linhagem da própria rodada (documento,
  data de conhecimento, versão, escopo, política), o nome vem da seleção das 335 (round14/selecao_335.parquet) e as
  colunas de instrumento e liquidez da v4 e de retorno ficam nulas (a liquidez e o retorno são medidos na formação);
- conferência: todas as colunas das 14.565 observações das 277 são idênticas à v10f (assert), inclusive as reapresentadas
  e as do ICPC 09, porque as 277 usam os mesmos insumos e o mesmo corte da variante reapresentada;
- trava das lacunas contra a v10f: as únicas falhas aceitas são as chaves das recuperadas (assert de zero inesperadas).
"""
from datetime import datetime, timezone
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.gap_diagnostics import panel_flags
from marketdata.services.panel_delivery import _derived_columns, build_panel, write_delivery
from marketdata.utils.files import compute_file_sha256

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
sys.path.insert(0, str(ROOT / "data/audits/desempenho_20261003"))
from pastas import pasta  # noqa: E402

V10F = ROOT / "data/exports/v10f_20261002"
AUDIT = ROOT / "data/audits/v10g_20261003"
RUN = pasta("v10g")
PIT, RESTATED = RUN / "pit/reintegrado", RUN / "restated/reintegrado"
PIT_GAPS, RESTATED_GAPS = RUN / "pit/lacunas_final", RUN / "restated/lacunas"
ICPC09 = RUN / "icpc09/regeneracao"
DOCS = AUDIT / "documents_v10g.parquet"
SELECTION = ROOT / "data/research/round14/selecao_335.parquet"
RECOVERED = "recovered_round14_boundary_review"
KEY = ["company_id", "reference_date"]
OLD_ROWS, OLD_COMPANIES = 14565, 277


def v10f_module():
    """Helpers of the v10f delivery (and, through it, of the v10d delivery), pointed at the v10g runs."""
    spec = importlib.util.spec_from_file_location("entrega_v10f", V10F / "entregar.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.O, module.PIT, module.RESTATED, module.DOCS = O, PIT, RESTATED, DOCS
    module.PIT_GAPS, module.RESTATED_GAPS, module.ICPC09 = PIT_GAPS, RESTATED_GAPS, ICPC09
    return module


def recovered_ids():
    sel = pl.read_parquet(SELECTION)
    return sel, sorted(sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list())


def new_rows(f, base, wide, sel):
    """Rows of the recovered companies' keys: as v10f's new_rows, with names from the 335 selection."""
    keys = wide.select(KEY).join(base.select(KEY), on=KEY, how="anti")
    meta = (pl.scan_parquet(PIT / "analytical_long.parquet").join(keys.lazy(), on=KEY, how="semi")
            .select(KEY + f.OBSERVATION + ["same_day_multiple_documents"]).collect(engine="streaming"))
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in f.OBSERVATION],
                                 pl.col("same_day_multiple_documents").fill_null(False).any().alias("same_day_multiple_documents_alert"))
    many = per.filter(pl.any_horizontal([pl.col(c).list.len() > 1 for c in f.OBSERVATION]))
    if many.height:
        raise ValueError(f"Metadados de observação divergentes em {many.height} chaves novas")
    per = per.with_columns([pl.col(c).list.first() for c in f.OBSERVATION])
    names = sel.select("company_id", "name")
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


def classify_gate(gate, ids58, cells):
    """Gate against v10f: the recovered companies' keys are new by construction. A per-(variable, cause) increase of the
    internal-gap count is expected only when it equals exactly the recovered companies' internal gaps of that variable
    and cause (the 277 are identical to v10f, so they add none). Anything else is unexpected."""
    if not gate.height:
        return gate.with_columns(pl.lit(None, pl.String).alias("classe"))
    explained = (cells.filter(pl.col("company_id").is_in(ids58) & (pl.col("gap_state") == "internal"))
                 .group_by("variable", pl.col("primary_cause").alias("cause")).len("explained"))
    gate = gate.join(explained, on=["variable", "cause"], how="left").with_columns(pl.col("explained").fill_null(0))
    return gate.with_columns(
        pl.when(pl.col("company_id").is_in(ids58)).then(pl.lit("companhia_recuperada"))
        .when((pl.col("failure") == "internal_count_increased_for_cause") & ((pl.col("after") - pl.col("before")) == pl.col("explained")))
        .then(pl.lit("contagem_por_causa_das_recuperadas"))
        .otherwise(pl.lit("inesperada")).alias("classe")).drop("explained")


def compare_277(v10f, panel):
    """Every column of the 277's observations against v10f (exact; floats within 1e-9 relative)."""
    old = panel.join(v10f.select(KEY), on=KEY, how="semi")
    if old.height != v10f.height:
        raise ValueError(f"chaves das 277: {old.height} na v10g, {v10f.height} na v10f")
    both = v10f.join(old.select(v10f.columns), on=KEY, suffix="__g", validate="1:1")
    changed = {}
    for c in v10f.columns:
        if c in KEY:
            continue
        a, b = pl.col(c), pl.col(c + "__g")
        if v10f.schema[c].is_float():
            diff = (a.is_null() != b.is_null()) | ((a - b).abs() > 1e-9 * pl.max_horizontal(a.abs(), b.abs(), pl.lit(1.0)))
        elif v10f.schema[c].is_nested():
            diff = a.ne_missing(b)
        else:
            diff = a.cast(pl.String).ne_missing(b.cast(pl.String))
        n = both.filter(diff).height
        if n:
            changed[c] = n
    return changed


def main():
    f = v10f_module()
    m = f.v10d_module()
    m.O, m.PIT, m.RESTATED, m.DOCS = O, PIT, RESTATED, DOCS
    sel, ids58 = recovered_ids()
    v10f = pl.read_parquet(V10F / "painel_fundamentos.parquet")
    assert v10f.height == OLD_ROWS and v10f["company_id"].n_unique() == OLD_COMPANIES
    wide = pl.read_parquet(PIT / "analytical_wide.parquet")
    base = v10f.select([c for c in v10f.columns if c not in _derived_columns(v10f) and not f.delivery_column(c)])
    added, null_columns = new_rows(f, base.select([c for c in base.columns if c not in wide.columns or c in KEY]), wide, sel)
    if set(added["company_id"].unique().to_list()) - set(ids58):
        raise ValueError("chave nova de companhia que não é recuperada")
    base = pl.concat([base.select(added.columns), added]).sort(KEY)
    base, refreshed = f.refresh_observation_metadata(base)
    pit_cells = pl.read_parquet(PIT_GAPS / "celulas.parquet")
    panel, late = build_panel(base, PIT, pit_cells)
    assert panel.height == OLD_ROWS + added.height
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
    assert panel.height == OLD_ROWS + added.height and panel["company_id"].n_unique() == OLD_COMPANIES + len(ids58)
    assert set(v10f.columns) <= set(panel.columns), sorted(set(v10f.columns) - set(panel.columns))
    panel = panel.select(v10f.columns + [c for c in panel.columns if c not in v10f.columns])
    changed_277 = compare_277(v10f, panel)
    hashes = write_delivery(panel, O)
    m.save("disponibilidade_temporal", late)
    values = pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + ["variable", "value", "result_known_at_observation_cutoff"]).collect(engine="streaming")
    cov = m.coverage(values, panel)
    m.save("cobertura_variavel", cov)
    group = pl.when(pl.col("company_id").is_in(ids58)).then(pl.lit("recuperadas")).otherwise(pl.lit("277"))
    cov_groups = (values.with_columns(group.alias("grupo")).group_by("variable", "grupo").agg(
        pl.len().alias("observacoes"), pl.col("value").count().alias("disponiveis"))
        .with_columns((pl.col("disponiveis") / pl.col("observacoes")).alias("fracao")).sort("variable", "grupo"))
    m.save("cobertura_recuperadas_vs_277", cov_groups)
    v10fcov = pl.read_parquet(V10F / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10f"))
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    v10f_cells = pl.read_parquet(ROOT / "data/audits/v10f_20261002/pit_completo2/lacunas_final/celulas.parquet")
    comp = cov.join(v10fcov, on=["variable", "scenario"], how="left").with_columns((pl.col("available") - pl.col("available_v10f")).alias("ganho_sobre_v10f")).join(
        internal(v10f_cells, "lacunas_internas_v10f").join(internal(pit_cells, "lacunas_internas_v10g"), on="variable", how="full", coalesce=True),
        on="variable", how="left")
    m.save("comparacao_v10f", comp.sort("scenario", "variable"))
    m.save("lacunas_taxonomia", pl.read_parquet(PIT_GAPS / "taxonomia.parquet"))
    m.save("lacunas_internas", pit_cells.filter(pl.col("gap_state") == "internal"))
    gate = classify_gate(pl.read_parquet(PIT_GAPS / "trava.parquet"), ids58, pit_cells)
    m.save("trava_vs_v10f", gate)
    unexpected = gate.filter(pl.col("classe") == "inesperada")
    cmp, summary = m.compare_restated(panel, restated_cells, pit_cells)
    m.save("pit_vs_reapresentado", cmp)
    m.save("pit_vs_reapresentado_resumo", summary)
    icpc_summary = pl.concat([panel.group_by(pl.col(f"icpc09_agreement_{w}").alias("classe")).len().with_columns(pl.lit(label).alias("janela"))
                              for w, label in [("quarter", "trimestre"), ("ttm", "ttm")]])
    m.save("icpc09_concordancia", icpc_summary)
    m.save("crescimento_base_unica_resumo", growth_summary)
    m.save("dicionario", pl.read_parquet(V10F / "dicionario.parquet"))
    guide = json.loads((V10F / "orientacoes.json").read_text(encoding="utf8"))
    guide[:0] = [{"assunto": "O que muda na v10g", "orientacao":
                  f"A v10f mais as 58 companhias recuperadas na reavaliação de 03/10/2026 (data/research/round14): {added.height} observações novas, "
                  f"{panel.height} no total, {panel['company_id'].n_unique()} companhias. Todas as colunas das 14.565 observações das 277 são idênticas à v10f. "
                  "Nas linhas das recuperadas, as colunas de instrumento e liquidez da v4 e as de retorno ficam vazias: a liquidez e o retorno são medidos "
                  "na formação. As recuperadas não têm mapeamentos contábeis curados nem regras documentais revisadas: seus controles contábeis são os "
                  "automáticos, como os anexos de 2010 e 2026 das 277."}]
    (O / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    cfg = json.loads((V10F / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v10g.xlsx"
    for sheet in cfg["sheets"]:
        if sheet["name"] == "Comparação":
            sheet["source"] = "comparacao_v10f.parquet"
            sheet["columns"] = [{"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
                                {"field": "available_v10f", "label": "Disponíveis v10f", "format": "0", "width": 15}, {"field": "available", "label": "Disponíveis v10g", "format": "0", "width": 15},
                                {"field": "ganho_sobre_v10f", "label": "Ganho sobre v10f", "format": "0", "width": 15},
                                {"field": "lacunas_internas_v10f", "label": "Lacunas internas v10f", "format": "0", "width": 19},
                                {"field": "lacunas_internas_v10g", "label": "Lacunas internas v10g", "format": "0", "width": 19}]
        if sheet["name"] == "Empresas":
            sheet["source"] = "empresas_v10g.parquet"  # built afterwards by empresas_v10g.py (the 335 companies)
        if sheet["name"] == "PIT x reapresentado":
            sheet["columns"] = [{"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
                                for c in summary.columns]
    missing = [c["field"] for s in cfg["sheets"] if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    assert not missing, missing
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v10g", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "companies": panel["company_id"].n_unique(),
                "columns": panel.width, "recovered_companies": len(ids58), "recovered_companies_with_rows": added["company_id"].n_unique(),
                "new_rows": added.height, "new_rows_by_year": added.group_by(pl.col("reference_date").cast(pl.String).str.slice(0, 4).alias("year")).len().sort("year").to_dicts(),
                "new_rows_null_external_columns": null_columns, "restated_rows": restated_panel.height, "late_refiled_documents": late_count,
                "previous_keys_identical_to_v10f": not changed_277, "previous_keys_changed_columns": changed_277,
                "observation_metadata_refreshed_from_lineage": refreshed,
                "inputs": {"painel_v10f": compute_file_sha256(V10F / "painel_fundamentos.parquet"), "pit_manifest": compute_file_sha256(PIT / "manifest.json"),
                           "restated_manifest": compute_file_sha256(RESTATED / "manifest.json"), "icpc09_manifest": compute_file_sha256(ICPC09 / "regeneration_manifest.json"),
                           "lacunas_pit": compute_file_sha256(PIT_GAPS / "celulas.parquet"), "lacunas_reapresentado": compute_file_sha256(RESTATED_GAPS / "celulas.parquet"),
                           "documents": compute_file_sha256(DOCS), "selecao_335": compute_file_sha256(SELECTION)},
                "runs_folder": str(RUN),
                "code": {p: compute_file_sha256(ROOT / p) for p in ["marketdata/services/panel_delivery.py", "marketdata/services/gap_diagnostics.py",
                                                                    "data/exports/v10d_20261001/entregar.py", "data/exports/v10f_20261002/entregar.py",
                                                                    str(Path(__file__).relative_to(ROOT))]},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}},
                "internal_gaps": {"v10f": v10f_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10g": pit_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10g_277": pit_cells.filter(~pl.col("company_id").is_in(ids58) & (pl.col("gap_state") == "internal")).height,
                                  "v10g_recuperadas": pit_cells.filter(pl.col("company_id").is_in(ids58) & (pl.col("gap_state") == "internal")).height,
                                  "v10g_unmapped": pit_cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure", "classe").len().sort("failure", "classe").to_dicts() if gate.height else []}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["rows", "companies", "new_rows", "recovered_companies_with_rows", "previous_keys_identical_to_v10f",
                                               "previous_keys_changed_columns", "internal_gaps", "gate_failures"]}, ensure_ascii=False, default=str))
    assert not changed_277, f"Colunas das 277 diferentes da v10f: {changed_277}"
    assert unexpected.height == 0, f"Falhas inesperadas na trava das lacunas: {unexpected.group_by('failure').len().to_dicts()}"


if __name__ == "__main__":
    main()
