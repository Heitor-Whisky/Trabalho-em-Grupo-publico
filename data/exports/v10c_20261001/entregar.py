"""Entrega v10c: painel PIT da v10b + variante reapresentada + lucro individual (ICPC 09).

Executar da raiz: python data/exports/v10c_20261001/entregar.py
Os valores PIT da v10b não mudam; as colunas novas vêm de dois runs separados.
"""
from datetime import datetime, timezone
import json
from pathlib import Path

import polars as pl

from marketdata.analytics.knowledge_quarters import quarter_end
from marketdata.services.gap_diagnostics import panel_flags
from marketdata.services.panel_delivery import write_delivery
from marketdata.utils.files import compute_file_sha256

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
V10B = ROOT / "data/exports/v10b_20260930"
AUDIT = ROOT / "data/audits/v10c_20261001"
RESTATED = AUDIT / "restated_completo/reintegrado"
ICPC09 = AUDIT / "icpc09_completo/regeneracao"
PIT_GAPS = ROOT / "data/audits/v10b_20260930/completo2/lacunas_final/celulas.parquet"
DOCS = ROOT / "data/audits/v10b_20260930/documents_v10b.parquet"
KEY = ["company_id", "reference_date"]
PANEL_GROWTH = ["revenue", "ebit", "net_income_total", "cfo"]
RESTATED_VARS = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "net_income_owners_quarter", "cfo_quarter",
                 "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm",
                 "revenue_ttm_yoy", "revenue_ttm_yoy_panel", "assets", "equity_total", "financial_debt_identified",
                 "net_debt_identified", "ebitda_ttm", "ebitda_estimated_ttm", "capex_ttm", "fcf_ttm"]
LABELS = {"revenue_quarter": "Receita do trimestre", "ebit_quarter": "EBIT do trimestre", "net_income_total_quarter": "Lucro líquido total do trimestre",
          "net_income_owners_quarter": "Lucro da controladora do trimestre", "cfo_quarter": "FCO do trimestre", "revenue_ttm": "Receita TTM",
          "ebit_ttm": "EBIT TTM", "net_income_total_ttm": "Lucro líquido total TTM", "net_income_owners_ttm": "Lucro da controladora TTM",
          "cfo_ttm": "FCO TTM", "revenue_ttm_yoy": "Crescimento da receita no corte (base verificada)", "revenue_ttm_yoy_panel": "Crescimento da receita entre observações",
          "assets": "Ativo total", "equity_total": "Patrimônio líquido total", "financial_debt_identified": "Dívida financeira identificada",
          "net_debt_identified": "Dívida líquida identificada", "ebitda_ttm": "EBITDA TTM", "ebitda_estimated_ttm": "EBITDA estimado TTM",
          "capex_ttm": "Capex TTM", "fcf_ttm": "FCL TTM"}
RATIOS = {"revenue_ttm_yoy", "revenue_ttm_yoy_panel"}


def save(name, frame):
    frame.write_parquet(O / f"{name}.parquet", compression="zstd")
    flat = frame.with_columns([pl.col(c).list.join(";") for c, t in frame.schema.items() if t.is_nested() and t.inner == pl.String])
    flat.drop([c for c, t in flat.schema.items() if t.is_nested()]).write_csv(O / f"{name}.csv")


def agreement(icpc, owners):
    return (pl.when(icpc.is_null()).then(pl.lit("sem_icpc09")).when(owners.is_null()).then(pl.lit("sem_oficial"))
            .when((icpc - owners).abs() <= 4000).then(pl.lit("concorda")).otherwise(pl.lit("diverge")))


def late_refilings():
    """Documentos cuja versão sobrevivente foi arquivada depois do documento do mesmo tipo do ano seguinte."""
    docs = pl.read_parquet(DOCS).select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String), "filing_date")
    prior = {d: quarter_end(d, -4) for d in docs["reference_date"].unique()}
    following = docs.select("company_id", "document_type", pl.col("reference_date").replace_strict(prior).alias("reference_date"),
                            pl.col("filing_date").alias("following_filing"))
    late = docs.join(following, on=["company_id", "document_type", "reference_date"]).filter(pl.col("filing_date") > pl.col("following_filing"))
    return sorted(set(late["document_key"]))


def growth_columns(panel, restated_wide):
    """Crescimento em base única (2c), alerta de base no painel reapresentado e ano anterior reapresentado no painel PIT (2a)."""
    prior = {d: quarter_end(d, -4) for d in panel["reference_date"].unique()}
    panel = panel.with_columns(pl.col("reference_date").replace_strict(prior).alias("_prior"))
    pit_prior = panel.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_pit_{v}") for v in PANEL_GROWTH])
    restated_prior = restated_wide.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_restated_{v}") for v in PANEL_GROWTH])
    # O crescimento do painel PIT divide o TTM de t pelo TTM publicado em t-4; se o ano anterior foi reapresentado depois, as bases podem diferir.
    panel = panel.join(pit_prior, on=["company_id", "_prior"], how="left", validate="m:1").join(
        restated_prior, on=["company_id", "_prior"], how="left", validate="m:1").with_columns(
        [pl.when(pl.col(f"{v}_ttm_yoy_panel").is_not_null() & pl.col(f"_restated_{v}").is_not_null() & pl.col(f"_pit_{v}").is_not_null())
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")).abs() > 4000).alias(f"{v}_ttm_yoy_panel__prior_restated") for v in PANEL_GROWTH]).with_columns(
        # Tamanho da reapresentação do ano anterior: (reapresentado - publicado em t-4) / |publicado em t-4|.
        [pl.when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") == False).then(0.0)
         .when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") & (pl.col(f"_pit_{v}") != 0))
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")) / pl.col(f"_pit_{v}").abs()).alias(f"{v}_ttm_yoy_panel__prior_restatement_pct") for v in PANEL_GROWTH])
    late = late_refilings()
    lineage = pl.scan_parquet(RESTATED / "analytical_long.parquet").filter(
        pl.col("variable").is_in(["revenue_ttm_yoy", "revenue_ttm_yoy_panel"]) & pl.col("value").is_not_null()).select(
        KEY + ["variable", "component_documents", "yoy_basis_alert"]).collect(engine="streaming")
    restated_late = lineage.filter(pl.col("variable") == "revenue_ttm_yoy").select(
        KEY + [pl.col("component_documents").list.eval(pl.element().is_in(late)).list.any().alias("_late")])
    alert = lineage.filter(pl.col("variable") == "revenue_ttm_yoy_panel").select(
        KEY + [pl.col("yoy_basis_alert").list.join(";").replace("", None).alias("revenue_ttm_yoy_panel_restated__basis_alert")])
    panel = panel.join(restated_late, on=KEY, how="left", validate="1:1").join(alert, on=KEY, how="left", validate="1:1")
    # Base única: reapresentado com base verificada; senão, o crescimento no corte do PIT. Nunca níveis de bases diferentes.
    # Documento reapresentado depois do documento do ano seguinte: só descarta o reapresentado se ele mudar a taxa.
    pit_ok = pl.col("revenue_ttm_yoy").is_not_null()
    late_conflict = pl.col("_late").fill_null(False) & (~pit_ok | ((pl.col("revenue_ttm_yoy_restated") - pl.col("revenue_ttm_yoy")).abs() > 1e-6))
    restated_ok = pl.col("revenue_ttm_yoy_restated").is_not_null() & ~late_conflict
    panel = panel.with_columns(
        pl.when(restated_ok).then(pl.col("revenue_ttm_yoy_restated")).when(pit_ok).then(pl.col("revenue_ttm_yoy")).alias("revenue_ttm_yoy_single_basis"),
        pl.when(restated_ok).then(pl.lit("reapresentada")).when(pit_ok).then(pl.lit("original_no_corte")).alias("revenue_ttm_yoy_single_basis__basis"),
        pl.when(restated_ok | ~pit_ok).then(None).when(pl.col("revenue_ttm_yoy_restated").is_not_null()).then(pl.lit("reapresentacao_tardia_do_documento"))
        .otherwise(pl.lit("reapresentado_sem_base_verificada")).alias("revenue_ttm_yoy_single_basis__fallback_reason"))
    panel = panel.drop([c for c in panel.columns if c.startswith("_")])
    summary = pl.concat([
        panel.group_by(pl.col("revenue_ttm_yoy_single_basis__basis").alias("classe"), pl.col("revenue_ttm_yoy_single_basis__fallback_reason").alias("detalhe"))
        .len().with_columns(pl.lit("revenue_ttm_yoy_single_basis").alias("variavel")),
        *[panel.filter(pl.col(f"{v}_ttm_yoy_panel__prior_restated").is_not_null()).group_by(
            pl.col(f"{v}_ttm_yoy_panel__prior_restated").cast(pl.String).alias("classe")).len().with_columns(
            pl.lit(None, pl.String).alias("detalhe"), pl.lit(f"{v}_ttm_yoy_panel__prior_restated").alias("variavel")) for v in PANEL_GROWTH],
        panel.filter(pl.col("revenue_ttm_yoy_panel_restated").is_not_null()).group_by(
            pl.col("revenue_ttm_yoy_panel_restated__basis_alert").is_not_null().cast(pl.String).alias("classe")).len().with_columns(
            pl.lit("com_alerta").alias("detalhe"), pl.lit("revenue_ttm_yoy_panel_restated__basis_alert").alias("variavel"))],
        how="diagonal").select("variavel", "classe", "detalhe", "len").sort("variavel", "classe", "detalhe")
    return panel, summary, len(late)


def main():
    pit = pl.read_parquet(V10B / "painel_fundamentos.parquet")
    restated_wide = pl.read_parquet(RESTATED / "analytical_wide.parquet")
    restated_cells = pl.read_parquet(AUDIT / "restated_completo/lacunas/celulas.parquet")
    # Variante reapresentada completa (inclui trimestres de 2010 publicados só como comparativos).
    names = pit.select("company_id", "name").unique("company_id")
    restated_panel = names.join(restated_wide, on="company_id", how="right").join(panel_flags(restated_cells), on=KEY, how="left").with_columns(
        pl.lit("as_restated").alias("vintage")).sort(KEY)
    save("painel_reapresentado", restated_panel)
    # Colunas reapresentadas e ICPC 09 no painel PIT (mesmas chaves).
    extra = restated_wide.select(KEY + [pl.col(v).alias(v + "_restated") for v in RESTATED_VARS if v in restated_wide.columns])
    icpc = pl.read_parquet(ICPC09 / "analytical_wide.parquet").select(KEY + [
        pl.col("net_income_total_quarter").alias("net_income_owners_icpc09_quarter"),
        pl.col("net_income_total_ttm").alias("net_income_owners_icpc09_ttm")])
    panel = pit.join(extra, on=KEY, how="left", validate="1:1").join(icpc, on=KEY, how="left", validate="1:1").with_columns(
        agreement(pl.col("net_income_owners_icpc09_quarter"), pl.col("net_income_owners_quarter")).alias("icpc09_agreement_quarter"),
        agreement(pl.col("net_income_owners_icpc09_ttm"), pl.col("net_income_owners_ttm")).alias("icpc09_agreement_ttm"))
    assert not any(c.startswith("_") for c in pit.columns)
    panel, growth_summary, late_count = growth_columns(panel, restated_wide)
    assert panel.height == pit.height == 14106
    assert panel.select(pit.columns).equals(pit), "Valores PIT da v10b alterados"
    hashes = write_delivery(panel, O)
    # PIT x reapresentado, por célula e por variável.
    long = []
    for v in RESTATED_VARS:
        if v not in pit.columns or v + "_restated" not in panel.columns:
            continue
        frame = panel.select(KEY + [pl.lit(v).alias("variable"), pl.col(v).alias("pit"), pl.col(v + "_restated").alias("restated")])
        long.append(frame)
    cmp = pl.concat(long).with_columns((pl.col("restated") - pl.col("pit")).alias("diferenca")).with_columns(
        pl.when(pl.col("pit").is_null() & pl.col("restated").is_null()).then(pl.lit("ambos_nulos"))
        .when(pl.col("pit").is_null()).then(pl.lit("so_reapresentado"))
        .when(pl.col("restated").is_null()).then(pl.lit("so_pit"))
        .when(pl.col("variable").is_in(sorted(RATIOS)) & ((pl.col("diferenca").abs() / pl.col("pit").abs().clip(lower_bound=1e-12)) <= 1e-9)).then(pl.lit("igual"))
        .when(~pl.col("variable").is_in(sorted(RATIOS)) & (pl.col("diferenca").abs() <= 4000)).then(pl.lit("igual"))
        .otherwise(pl.lit("reapresentado")).alias("classe"))
    # Documentos de origem e data de disponibilidade de cada valor reapresentado.
    lineage = pl.scan_parquet(RESTATED / "analytical_long.parquet").filter(pl.col("variable").is_in(RESTATED_VARS)).select(
        KEY + ["variable", pl.col("result_available_from").alias("restated_available_from"),
               pl.col("component_documents").alias("restated_documents")]).collect(engine="streaming")
    cmp = cmp.join(lineage, on=KEY + ["variable"], how="left", validate="1:1")
    save("pit_vs_reapresentado", cmp)
    summary = cmp.group_by("variable").agg(
        *[(pl.col("classe") == c).sum().alias(c) for c in ["igual", "reapresentado", "so_pit", "so_reapresentado", "ambos_nulos"]],
        (pl.col("diferenca").abs() / pl.col("pit").abs()).filter(pl.col("classe") == "reapresentado").median().alias("mediana_diferenca_relativa")).sort("variable")
    pit_gaps = pl.read_parquet(PIT_GAPS)
    internal = lambda c, n: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(n)
    # Mesmas chaves do painel PIT; as chaves extras do reapresentado (2010 e comparativos) ficam fora da comparação.
    common = restated_cells.join(pit_gaps.select("company_id", "reference_date", "variable"), on=["company_id", "reference_date", "variable"], how="semi")
    available = lambda c, n: c.filter(pl.col("gap_state") == "available").group_by("variable").len(n)
    summary = summary.join(internal(pit_gaps, "lacunas_internas_pit"), on="variable", how="left").join(
        internal(common, "lacunas_internas_reapresentado"), on="variable", how="left").join(
        available(pit_gaps, "disponiveis_pit"), on="variable", how="left").join(available(common, "disponiveis_reapresentado"), on="variable", how="left")
    save("pit_vs_reapresentado_resumo", summary)
    icpc_summary = panel.group_by("icpc09_agreement_quarter").len().rename({"icpc09_agreement_quarter": "classe"}).with_columns(pl.lit("trimestre").alias("janela"))
    icpc_summary = pl.concat([icpc_summary, panel.group_by("icpc09_agreement_ttm").len().rename({"icpc09_agreement_ttm": "classe"}).with_columns(pl.lit("ttm").alias("janela"))])
    save("icpc09_concordancia", icpc_summary)
    save("crescimento_base_unica_resumo", growth_summary)
    # Excel: configuração da v10b + colunas novas + abas de comparação.
    cfg = json.loads((V10B / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v10c.xlsx"
    for sheet in cfg["sheets"]:
        if not Path(sheet["source"]).is_absolute() and not sheet["source"].startswith(".."):
            sheet["source"] = "../v10b_20260930/" + sheet["source"]
        if sheet["name"] == "Painel":
            sheet["source"] = "painel_fundamentos.parquet"
            sheet["columns"] += [{"field": v + "_restated", "label": f"{LABELS[v]} — reapresentado [{v}_restated]",
                                  "format": "0.00%" if v in RATIOS else "#,##0.00;[Red](#,##0.00)", "width": 27} for v in RESTATED_VARS if v + "_restated" in panel.columns]
            sheet["columns"] += [{"field": "net_income_owners_icpc09_quarter", "label": "Lucro da controladora pelo lucro individual (ICPC 09) — trimestre", "format": "#,##0.00;[Red](#,##0.00)", "width": 27},
                                 {"field": "net_income_owners_icpc09_ttm", "label": "Lucro da controladora pelo lucro individual (ICPC 09) — TTM", "format": "#,##0.00;[Red](#,##0.00)", "width": 27},
                                 {"field": "icpc09_agreement_quarter", "label": "ICPC 09 x oficial — trimestre", "format": "@", "width": 16},
                                 {"field": "icpc09_agreement_ttm", "label": "ICPC 09 x oficial — TTM", "format": "@", "width": 16}]
            sheet["columns"] += [{"field": "revenue_ttm_yoy_panel_restated__basis_alert", "label": "Alerta de base [revenue_ttm_yoy_panel_restated]", "format": "@", "width": 30},
                                 {"field": "revenue_ttm_yoy_single_basis", "label": "Crescimento da receita em base única [revenue_ttm_yoy_single_basis]", "format": "0.00%", "width": 22},
                                 {"field": "revenue_ttm_yoy_single_basis__basis", "label": "Base usada [revenue_ttm_yoy_single_basis]", "format": "@", "width": 20},
                                 {"field": "revenue_ttm_yoy_single_basis__fallback_reason", "label": "Por que não o reapresentado [revenue_ttm_yoy_single_basis]", "format": "@", "width": 30}]
            for v in PANEL_GROWTH:
                sheet["columns"] += [{"field": f"{v}_ttm_yoy_panel__prior_restated", "label": f"Ano anterior reapresentado depois? [{v}_ttm_yoy_panel]", "format": "General", "width": 22},
                                     {"field": f"{v}_ttm_yoy_panel__prior_restatement_pct", "label": f"Tamanho da reapresentação do ano anterior [{v}_ttm_yoy_panel]", "format": "0.00%", "width": 22}]
    cfg["sheets"].append({"name": "PIT x reapresentado", "source": "pit_vs_reapresentado_resumo.parquet", "columns": [
        {"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
        for c in summary.columns]})
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    for name in ["orientacoes.json"]:
        guide = json.loads((V10B / name).read_text(encoding="utf8"))
        guide.insert(0, {"assunto": "O que muda na v10c",
            "orientacao": "Os valores point-in-time da v10b não mudam. Cada variável principal ganha uma coluna *_restated: o valor mais recente publicado para a mesma janela (comparativos reapresentados em documentos posteriores), num corte fixo. Use-a para análises de séries comparáveis, nunca para prever retornos. O painel reapresentado completo, com 2010, está em painel_reapresentado.parquet. As colunas net_income_owners_icpc09_* trazem o lucro líquido individual (ICPC 09) ao lado do lucro da controladora oficial, com a flag de concordância; não preenchem a coluna oficial."})
        guide.insert(1, {"assunto": "Crescimento comparável (v10c)",
            "orientacao": "Para crescimento da receita use revenue_ttm_yoy_single_basis: nunca divide números de bases contábeis diferentes. Usa o crescimento reapresentado quando a base foi verificada (coluna __basis = reapresentada) e, senão, o crescimento no corte do PIT, calculado na base do documento da época (original_no_corte). Não divida *_ttm_restated de t por *_ttm_restated de t-4 por conta própria: no ano de uma reapresentação o ano anterior pode não existir na base nova. Nos crescimentos entre observações (*_ttm_yoy_panel), a coluna __prior_restated = true indica que o ano anterior foi reapresentado depois e a taxa pode misturar bases."})
        (O / name).write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    for sheet in cfg["sheets"]:
        if sheet["name"] == "Como usar":
            sheet["source"] = "orientacoes.json"
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v10c", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "columns": panel.width,
                "restated_rows": restated_panel.height, "late_refiled_documents": late_count, "inputs": {"painel_v10b": compute_file_sha256(V10B / "painel_fundamentos.parquet"),
                "restated_manifest": compute_file_sha256(RESTATED / "manifest.json"), "icpc09_manifest": compute_file_sha256(ICPC09 / "regeneration_manifest.json")},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(summary)
    print(icpc_summary)
    print(growth_summary)


if __name__ == "__main__":
    main()
