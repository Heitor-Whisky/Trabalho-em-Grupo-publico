"""Entrega do painel contábil v11: o painel v10g mais as 33 companhias da round15 (as 32 e a Atom/Fictor), refeito pela rodada
contábil única da v11 (PIT, reapresentada e ICPC 09 das 368 companhias). Plano: docs/pesquisa/PLANO_V11.md.

Executar da raiz, depois da rodada, da cópia conferida e das lacunas finais: python data/exports/v11_20261004/entregar.py
Não recalcula fórmulas: lê as rodadas reintegradas e os diagnósticos de lacunas da v11 (pasta "v11" de
data/audits/desempenho_20261003/locais.json). Mesmo procedimento da entrega v10g (data/exports/v10g_20261003/entregar.py, cujas
funções são reaproveitadas), com estas diferenças:
- as colunas de observação (documento, data de conhecimento, versão, escopo e política) de TODAS as chaves vêm da linhagem da
  própria rodada: a política de escopo v11 (E06 a) muda a versão e o sha256 de todas as observações, e o inventário v11 muda
  documentos de observação (E06 b, Tenda);
- chaves novas: as das 33 companhias novas (nome da seleção v11; colunas de instrumento, liquidez e retorno nulas, como na v10g);
- conferência contra a v10g, coluna a coluna e por companhia: fora as colunas da política de escopo, só podem mudar as companhias
  com mudança contábil documentada (regras novas do catálogo v3 dos temas E05 e E07; E06 a, b e c). Qualquer outra é falha;
- trava das lacunas contra a v10g: as falhas aceitas são as das companhias novas e as das companhias com mudança documentada.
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

V10G = ROOT / "data/exports/v10g_20261003"
AUDIT = ROOT / "data/audits/v11_20261004"
RUN = pasta("v11")
PIT, RESTATED = RUN / "pit/reintegrado", RUN / "restated/reintegrado"
PIT_GAPS, RESTATED_GAPS = RUN / "pit/lacunas_final", RUN / "restated/lacunas"
ICPC09 = RUN / "icpc09/regeneracao"
DOCS = AUDIT / "documents_v11.parquet"
SELECTION = ROOT / "data/research/round15/selecao_v11.parquet"
UNIVERSE = ROOT / "data/research/round15/universo_v11.parquet"
CATALOG_V3 = AUDIT / "documentary_control_rules_v3.json"
KEY = ["company_id", "reference_date"]
OLD_ROWS, OLD_COMPANIES = 17801, 335
SCOPE_COLUMNS = {"scope_policy_version", "scope_policy_sha256"}
E06 = {"BR_CVM_024929": "TIM: escopo individual com ausência documentada do consolidado (E06 a)",
       "BR_CVM_018368": "Rio Paranapanema: escopo individual com ausência documentada do consolidado (E06 a)",
       "BR_CVM_021148": "Tenda: DFP 125703 retirado do inventário (E06 b)", "BR_CVM_020451": "RNI: economic_starts do DFP 81209 (E06 c)",
       "BR_CVM_014664": "Schulz: economic_starts do DFP 91218 (E06 c)"}


def v10g_module():
    """Helpers of the v10g delivery (and, through it, of the v10f and v10d deliveries), pointed at the v11 runs."""
    spec = importlib.util.spec_from_file_location("entrega_v10g", V10G / "entregar.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.O, module.PIT, module.RESTATED, module.DOCS, module.SELECTION = O, PIT, RESTATED, DOCS, SELECTION
    module.PIT_GAPS, module.RESTATED_GAPS, module.ICPC09 = PIT_GAPS, RESTATED_GAPS, ICPC09
    return module


def allowed_companies():
    rules = json.loads(CATALOG_V3.read_text("utf8"))["v11_changed_companies"]
    return {**{c: "regras novas do catálogo documental v3 (E05/E07)" for c in rules},
            **{c: "regras novas de metadados de período do catálogo v3 (E07)" for c in metadata_rule_companies(ROOT)}, **E06}


def metadata_rule_companies(root):
    """Companies with new documentary period rules in the metadata catalog v3 (E07; applied at each observation cutoff)."""
    old = {r["rule_id"] for r in json.loads((root / "data/audits/v10b_20260930/documentary_metadata_v2.json").read_text("utf8"))["rules"]}
    new = json.loads((root / "data/audits/v11_20261004/documentary_metadata_v3.json").read_text("utf8"))["rules"]
    return sorted({r["match"]["company_id"] for r in new if r["rule_id"] not in old})


def observation_columns(f, base):
    """f.OBSERVATION columns of every key from the run lineage (one value per key), with the alerts derived from them."""
    columns = [c for c in f.OBSERVATION if c in base.columns]
    meta = pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + f.OBSERVATION).collect(engine="streaming")
    per = meta.group_by(KEY).agg(*[pl.col(c).drop_nulls().unique() for c in f.OBSERVATION])
    many = per.filter(pl.any_horizontal([pl.col(c).list.len() > 1 for c in f.OBSERVATION]))
    if many.height:
        raise ValueError(f"Metadados de observação divergentes em {many.height} chaves")
    per = per.with_columns([pl.col(c).list.first() for c in f.OBSERVATION]).with_columns(pl.col("reference_date").cast(base.schema["reference_date"]))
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


def compare_previous(old, panel, allowed):
    """Every column of the v10g keys against v10g (exact; floats within 1e-9 relative), by company: scope-policy columns change
    everywhere; anything else only in companies with a documented change."""
    common = panel.join(old.select(KEY), on=KEY, how="semi")
    if common.height != old.height:
        raise ValueError(f"chaves da v10g: {common.height} na v11, {old.height} na v10g")
    both = old.join(common.select(old.columns), on=KEY, suffix="__v11", validate="1:1")
    rows = []
    for c in old.columns:
        if c in KEY:
            continue
        a, b = pl.col(c), pl.col(c + "__v11")
        if old.schema[c].is_float():
            diff = (a.is_null() != b.is_null()) | ((a - b).abs() > 1e-9 * pl.max_horizontal(a.abs(), b.abs(), pl.lit(1.0)))
        elif old.schema[c].is_nested():
            diff = a.ne_missing(b)
        else:
            diff = a.cast(pl.String).ne_missing(b.cast(pl.String))
        for r in both.filter(diff).group_by("company_id").len().iter_rows(named=True):
            cause = "politica_de_escopo_v11" if c in SCOPE_COLUMNS else allowed.get(r["company_id"], "INESPERADA")
            rows.append(dict(coluna=c, company_id=r["company_id"], linhas=r["len"], causa=cause))
    return pl.DataFrame(rows, schema={"coluna": pl.String, "company_id": pl.String, "linhas": pl.UInt32, "causa": pl.String})


def classify_gate(gate, explained_ids, cells):
    """Gate against v10g: keys and gaps of the new companies and of the companies with a documented change are expected. A
    per-(variable, cause) increase of the internal-gap count is expected only up to those companies' internal gaps."""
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


def main():
    g = v10g_module()
    f = g.v10f_module()
    m = f.v10d_module()
    m.O, m.PIT, m.RESTATED, m.DOCS = O, PIT, RESTATED, DOCS
    sel = pl.read_parquet(SELECTION)
    universe = pl.read_parquet(UNIVERSE)
    new_ids = sorted(universe.filter(pl.col("new_v11") | (pl.col("review_round15") == "periodo_da_companhia"))["company_id"].to_list())
    allowed = allowed_companies()
    v10g = pl.read_parquet(V10G / "painel_fundamentos.parquet")
    assert v10g.height == OLD_ROWS and v10g["company_id"].n_unique() == OLD_COMPANIES
    wide = pl.read_parquet(PIT / "analytical_wide.parquet")
    base = v10g.select([c for c in v10g.columns if c not in _derived_columns(v10g) and not f.delivery_column(c)])
    lost = base.select(KEY).join(wide.select(KEY).with_columns(pl.col("reference_date").cast(base.schema["reference_date"])), on=KEY, how="anti")
    if lost.height:
        raise ValueError(f"chaves da v10g ausentes da rodada v11: {lost.head(5).rows()}")
    added, null_columns = g.new_rows(f, base.select([c for c in base.columns if c not in wide.columns or c in KEY]), wide, sel)
    if set(added["company_id"].unique().to_list()) - set(new_ids):
        raise ValueError("chave nova de companhia que não é nova na v11")
    base = pl.concat([base.select(added.columns), added]).sort(KEY)
    base, observation_changed = observation_columns(f, base)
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
    assert panel.height == OLD_ROWS + added.height and panel["company_id"].n_unique() == OLD_COMPANIES + added["company_id"].n_unique()
    assert set(v10g.columns) <= set(panel.columns), sorted(set(v10g.columns) - set(panel.columns))
    panel = panel.select(v10g.columns + [c for c in panel.columns if c not in v10g.columns])
    changes = compare_previous(v10g, panel, allowed)
    m.save("mudancas_vs_v10g", changes.sort("causa", "coluna", "company_id"))
    unexpected_changes = changes.filter(pl.col("causa") == "INESPERADA")
    hashes = write_delivery(panel, O)
    m.save("disponibilidade_temporal", late)
    values = pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + ["variable", "value", "result_known_at_observation_cutoff"]).collect(engine="streaming")
    cov = m.coverage(values, panel)
    m.save("cobertura_variavel", cov)
    group = pl.when(pl.col("company_id").is_in(new_ids)).then(pl.lit("novas_v11")).otherwise(pl.lit("335_v10g"))
    cov_groups = (values.with_columns(group.alias("grupo")).group_by("variable", "grupo").agg(
        pl.len().alias("observacoes"), pl.col("value").count().alias("disponiveis"))
        .with_columns((pl.col("disponiveis") / pl.col("observacoes")).alias("fracao")).sort("variable", "grupo"))
    m.save("cobertura_novas_vs_v10g", cov_groups)
    v10gcov = pl.read_parquet(V10G / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10g"))
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    v10g_cells = pl.read_parquet(ROOT / "data/audits/v10g_20261003/pit/lacunas_final/celulas.parquet")
    comp = cov.join(v10gcov, on=["variable", "scenario"], how="left").with_columns((pl.col("available") - pl.col("available_v10g")).alias("ganho_sobre_v10g")).join(
        internal(v10g_cells, "lacunas_internas_v10g").join(internal(pit_cells, "lacunas_internas_v11"), on="variable", how="full", coalesce=True),
        on="variable", how="left")
    m.save("comparacao_v10g", comp.sort("scenario", "variable"))
    m.save("lacunas_taxonomia", pl.read_parquet(PIT_GAPS / "taxonomia.parquet"))
    m.save("lacunas_internas", pit_cells.filter(pl.col("gap_state") == "internal"))
    gate = classify_gate(pl.read_parquet(PIT_GAPS / "trava.parquet"), sorted(set(new_ids) | set(allowed)), pit_cells)
    m.save("trava_vs_v10g", gate)
    unexpected = gate.filter(pl.col("classe") == "inesperada")
    cmp, summary = m.compare_restated(panel, restated_cells, pit_cells)
    m.save("pit_vs_reapresentado", cmp)
    m.save("pit_vs_reapresentado_resumo", summary)
    icpc_summary = pl.concat([panel.group_by(pl.col(f"icpc09_agreement_{w}").alias("classe")).len().with_columns(pl.lit(label).alias("janela"))
                              for w, label in [("quarter", "trimestre"), ("ttm", "ttm")]])
    m.save("icpc09_concordancia", icpc_summary)
    m.save("crescimento_base_unica_resumo", growth_summary)
    m.save("dicionario", pl.read_parquet(V10G / "dicionario.parquet"))
    changed_companies = sorted(set(changes.filter(pl.col("causa") != "politica_de_escopo_v11")["company_id"].to_list()))
    guide = json.loads((V10G / "orientacoes.json").read_text(encoding="utf8"))
    guide[:0] = [{"assunto": "O que muda na v11", "orientacao":
                  f"A v10g refeita numa rodada contábil única com as correções da revisão v11 (docs/pesquisa/PLANO_V11.md) e mais 33 companhias "
                  f"(as 32 da round15 e a Atom/Fictor, só no regime de 2020-06-30 a 2024-12-10 na base didática): {added.height} observações novas, "
                  f"{panel.height} no total, {panel['company_id'].n_unique()} companhias. Nas chaves da v10g mudam a versão e o sha256 da política de "
                  f"escopo (todas) e os valores de {len(changed_companies)} companhias com mudança documentada (mudancas_vs_v10g.parquet). "
                  "Nas linhas das companhias novas, as colunas de instrumento e liquidez da v4 e as de retorno ficam vazias: a liquidez e o "
                  "retorno são medidos na formação."}]
    (O / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    cfg = json.loads((V10G / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v11.xlsx"
    for sheet in cfg["sheets"]:
        if sheet["name"] == "Comparação":
            sheet["source"] = "comparacao_v10g.parquet"
            sheet["columns"] = [{"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
                                {"field": "available_v10g", "label": "Disponíveis v10g", "format": "0", "width": 15}, {"field": "available", "label": "Disponíveis v11", "format": "0", "width": 15},
                                {"field": "ganho_sobre_v10g", "label": "Ganho sobre v10g", "format": "0", "width": 15},
                                {"field": "lacunas_internas_v10g", "label": "Lacunas internas v10g", "format": "0", "width": 19},
                                {"field": "lacunas_internas_v11", "label": "Lacunas internas v11", "format": "0", "width": 19}]
        if sheet["name"] == "Empresas":
            sheet["source"] = "empresas_v11.parquet"  # built afterwards by empresas_v11.py (the 368 companies)
        if sheet["name"] == "PIT x reapresentado":
            sheet["columns"] = [{"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
                                for c in summary.columns]
    missing = [c["field"] for s in cfg["sheets"] if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    assert not missing, missing
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v11", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "companies": panel["company_id"].n_unique(),
                "columns": panel.width, "new_companies": len(new_ids), "new_companies_with_rows": added["company_id"].n_unique(),
                "new_rows": added.height, "new_rows_by_year": added.group_by(pl.col("reference_date").cast(pl.String).str.slice(0, 4).alias("year")).len().sort("year").to_dicts(),
                "new_rows_null_external_columns": null_columns, "restated_rows": restated_panel.height, "late_refiled_documents": late_count,
                "observation_columns_refreshed_from_lineage": observation_changed, "observation_metadata_refreshed_from_lineage": refreshed,
                "previous_keys_changed": changes.group_by("causa").agg(pl.col("linhas").sum(), pl.col("company_id").n_unique().alias("companhias"),
                                                                       pl.col("coluna").n_unique().alias("colunas")).sort("causa").to_dicts(),
                "companies_with_documented_changes": changed_companies, "unexpected_changes": unexpected_changes.to_dicts(),
                "inputs": {"painel_v10g": compute_file_sha256(V10G / "painel_fundamentos.parquet"), "pit_manifest": compute_file_sha256(PIT / "manifest.json"),
                           "restated_manifest": compute_file_sha256(RESTATED / "manifest.json"), "icpc09_manifest": compute_file_sha256(ICPC09 / "regeneration_manifest.json"),
                           "lacunas_pit": compute_file_sha256(PIT_GAPS / "celulas.parquet"), "lacunas_reapresentado": compute_file_sha256(RESTATED_GAPS / "celulas.parquet"),
                           "documents": compute_file_sha256(DOCS), "selecao_v11": compute_file_sha256(SELECTION), "catalogo_v3": compute_file_sha256(CATALOG_V3)},
                "runs_folder": str(RUN),
                "code": {p: compute_file_sha256(ROOT / p) for p in ["marketdata/services/panel_delivery.py", "marketdata/services/gap_diagnostics.py",
                                                                    "data/exports/v10d_20261001/entregar.py", "data/exports/v10f_20261002/entregar.py",
                                                                    "data/exports/v10g_20261003/entregar.py", str(Path(__file__).relative_to(ROOT))]},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}},
                "internal_gaps": {"v10g": v10g_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v11": pit_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v11_novas": pit_cells.filter(pl.col("company_id").is_in(new_ids) & (pl.col("gap_state") == "internal")).height,
                                  "v11_unmapped": pit_cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure", "classe").len().sort("failure", "classe").to_dicts() if gate.height else []}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: manifest[k] for k in ["rows", "companies", "new_rows", "new_companies_with_rows", "previous_keys_changed",
                                               "companies_with_documented_changes", "unexpected_changes", "internal_gaps", "gate_failures"]},
                     ensure_ascii=False, default=str)[:6000])
    assert not unexpected_changes.height, "Colunas alteradas em companhias sem mudança documentada"
    assert unexpected.height == 0, f"Falhas inesperadas na trava das lacunas: {unexpected.group_by('failure').len().to_dicts()}"


if __name__ == "__main__":
    main()
