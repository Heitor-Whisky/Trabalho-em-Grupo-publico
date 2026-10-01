"""Entrega v10b: v10a + DFP 2010 como histórico + correção de datas de início (catálogo v2).

Executar da raiz do projeto: python data/exports/v10b_20260930/entregar.py
Não recalcula fórmulas: lê o run reintegrado e o diagnóstico de lacunas.
"""
from datetime import datetime, timezone
import json
from pathlib import Path

import polars as pl

from marketdata.services.panel_delivery import build_panel, write_delivery
from marketdata.utils.files import compute_file_sha256

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
V9 = ROOT / "data/exports/ttm_integrado_20260926"
V10A = ROOT / "data/exports/v10a_20260930"
AUDIT = ROOT / "data/audits/v10b_20260930"
RUN = AUDIT / "completo2/reintegrado"
GAPS = AUDIT / "completo2/lacunas_final"
BASELINE = ROOT / "data/audits/lacunas_v9_20260929/celulas.parquet"
KEY = ["company_id", "reference_date"]
CORE = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "cfo_quarter",
        "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "cfo_ttm"]
NEW = {
    "revenue_ttm_yoy_panel": ("Crescimento da receita TTM entre observações (painel)", "Receita TTM publicada em t ÷ receita TTM publicada em t−4 trimestres − 1"),
    "ebit_ttm_yoy_panel": ("Crescimento do EBIT TTM entre observações (painel)", "EBIT TTM publicado em t ÷ EBIT TTM publicado em t−4 − 1; indefinido se o denominador ≤ 0"),
    "net_income_total_ttm_yoy_panel": ("Crescimento do lucro líquido total TTM entre observações (painel)", "Lucro líquido total TTM em t ÷ em t−4 − 1; indefinido se o denominador ≤ 0"),
    "cfo_ttm_yoy_panel": ("Crescimento do FCO TTM entre observações (painel)", "FCO TTM em t ÷ FCO TTM em t−4 − 1; indefinido se o denominador ≤ 0"),
}


def save(name, frame):
    frame.write_parquet(O / f"{name}.parquet", compression="zstd")
    if not any(t.is_nested() for t in frame.schema.values()):
        frame.write_csv(O / f"{name}.csv")
    else:
        frame.with_columns([pl.col(c).list.join(";") for c, t in frame.schema.items() if t.is_nested() and t.inner == pl.String]).drop(
            [c for c, t in frame.schema.items() if t.is_nested() and t.inner != pl.String]).write_csv(O / f"{name}.csv")


def coverage(values, panel):
    cov = values.join(panel.select(KEY + ["liquidity_95"]), on=KEY, validate="m:1")
    frames = []
    for label, f in [("Base completa", cov), ("Presença anterior de 95%", cov.filter(pl.col("liquidity_95")))]:
        frames.append(f.group_by("variable").agg(
            pl.len().alias("observations"), pl.col("value").count().alias("available"),
            pl.col("company_id").filter(pl.col("value").is_not_null()).n_unique().alias("companies_with_value"),
            (pl.col("value").is_not_null() & (pl.col("result_known_at_observation_cutoff") == True)).sum().alias("known_at_cutoff"),
        ).with_columns(pl.lit(label).alias("scenario")))
    return pl.concat(frames).sort("scenario", "variable")


def main():
    old = pl.read_parquet(V9 / "painel_fundamentos.parquet")
    cells = pl.read_parquet(GAPS / "celulas.parquet")
    panel, late = build_panel(old, RUN, cells)
    assert panel.height == old.height == 14106 and panel["company_id"].n_unique() == 277
    hashes = write_delivery(panel, O)
    save("disponibilidade_temporal", late)
    values = pl.scan_parquet(RUN / "analytical_long.parquet").select(
        KEY + ["variable", "value", "result_known_at_observation_cutoff", "calculation_route"]).collect()
    cov = coverage(values, panel)
    save("cobertura_variavel", cov)
    # Comparação com a v9: cobertura e lacunas internas por variável.
    v9cov = pl.read_parquet(V9 / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v9"))
    v10acov = pl.read_parquet(V10A / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10a"))
    comp = cov.join(v9cov, on=["variable", "scenario"], how="left").join(v10acov, on=["variable", "scenario"], how="left").with_columns(
        (pl.col("available") - pl.col("available_v9")).alias("ganho"), (pl.col("available") - pl.col("available_v10a")).alias("ganho_sobre_v10a"))
    before = pl.read_parquet(BASELINE)
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    v10a_cells = pl.read_parquet(ROOT / "data/audits/v10a_20260929/completo/lacunas_final/celulas.parquet")
    gaps = internal(before, "lacunas_internas_v9").join(internal(v10a_cells, "lacunas_internas_v10a"), on="variable", how="full", coalesce=True).join(
        internal(cells, "lacunas_internas_v10b"), on="variable", how="full", coalesce=True).fill_null(0)
    comp = comp.join(gaps, on="variable", how="left")
    save("comparacao_v9", comp.sort("scenario", "variable"))
    save("lacunas_taxonomia", pl.read_parquet(GAPS / "taxonomia.parquet"))
    save("lacunas_internas", cells.filter(pl.col("gap_state") == "internal"))
    gate = pl.read_parquet(GAPS / "trava.parquet") if (GAPS / "trava.parquet").exists() else pl.DataFrame()
    save("trava_vs_v9", gate)
    # Dicionário: v9 + variáveis novas + colunas de sinalização.
    dic = pl.read_parquet(V9 / "dicionario.parquet")
    extra = [{"variable": v, "label": label, "period": "Doze meses exatos em t e em t−4 trimestres, cada um no corte da própria observação.",
              "unit": "razão adimensional (base 1)", "definition": label + ". Coluna separada; não substitui o crescimento no corte.",
              "formula": formula, "restriction_note": "Hipótese cross_vintage_ttm_growth: não verifica base contábil comum entre as safras. yoy_basis_alert e yoy_restatement_gap na linhagem.",
              "alias_of": None} for v, (label, formula) in NEW.items()]
    extra += [{"variable": "V__gap / V__gap_cause / V__gap_operand / V__route_class", "label": "Sinalização de lacunas por variável",
               "period": "Mesma célula da variável V.", "unit": "texto",
               "definition": "Estado (available, internal, leading, trailing, never), causa principal (vocabulário fechado), operando ausente e família de rota do valor.",
               "formula": "docs/pesquisa/LACUNAS_INTERNAS.md", "restriction_note": "Diagnóstico; nenhum valor é preenchido.", "alias_of": None},
              {"variable": "knowledge_date_after_next_observation", "label": "Valor disponível só após o corte da observação seguinte",
               "period": "Linha.", "unit": "verdadeiro/falso", "definition": "Algum componente da linha tem disponibilidade posterior ao recebimento da próxima observação da mesma companhia.",
               "formula": "last_component_available_from > knowledge_date(t+1)", "restriction_note": "Para estudos de retorno, excluir ou reancorar o sinal.", "alias_of": None}]
    save("dicionario", pl.concat([dic, pl.DataFrame(extra)], how="diagonal_relaxed"))
    # Orientações do Excel.
    guide = json.loads((V9 / "orientacoes.json").read_text(encoding="utf8"))
    guide.insert(0, {"assunto": "O que muda na v10b",
        "orientacao": "Sobre a v10a: (1) o DFP 2010 entra como histórico e completa TTM de 2011 (nenhuma linha de 2010 no painel); (2) datas de início erradas em janelas anuais de DFP (ex.: 2018-12-01 em vez de 2018-01-01) foram corrigidas somente com evidência estruturada da CVM; (3) o diagnóstico distingue transição de escopo de janela não publicada."})
    guide.insert(1, {"assunto": "O que muda na v10a",
        "orientacao": "Mesmas 277 companhias e 14.106 observações da v9. Três rotas novas: (1) células recalculadas no primeiro recebimento posterior quando um ITR/DFP de período anterior foi reapresentado depois do corte; (2) crescimento TTM entre observações em colunas *_ttm_yoy_panel; (3) ano fiscal fora de dezembro (CAMIL). Valores recuperados por (1) ficam marcados como conhecidos após o corte."})
    guide.insert(2, {"assunto": "Lacunas sinalizadas",
        "orientacao": "Nenhuma lacuna interna é silenciosa: para cada variável principal há colunas __gap (estado), __gap_cause (causa) e __gap_operand. A aba Lacunas resume as causas; docs/pesquisa/LACUNAS_INTERNAS.md explica o vocabulário."})
    (O / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    # Configuração do Excel: v9 + colunas novas + abas de lacunas.
    cfg = json.loads((V9 / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx"
    sheets = []
    for sheet in cfg["sheets"]:
        if sheet["name"] in {"Diagnóstico", "Cobertura conjunta"}:
            continue
        if sheet["name"] == "Empresas":
            sheet["source"] = str(Path("../..") / "audits/continuidade_fundamentos_B_20260918/excel_aux_mestrado/empresas_mestrado.parquet")
        if sheet["name"] == "Painel":
            sheet["columns"] += [{"field": v, "label": f"{label} [{v}]", "format": "0.00%", "width": 27} for v, (label, _) in NEW.items()]
            sheet["columns"] += [{"field": "knowledge_date_after_next_observation", "label": "Valor disponível só após a observação seguinte?", "format": "General", "width": 26},
                                 {"field": "core_internal_gap_count", "label": "Lacunas internas na linha", "format": "0", "width": 18}]
            for v in CORE + ["revenue_ttm_yoy_panel"]:
                sheet["columns"] += [{"field": f"{v}__gap", "label": f"Estado [{v}]", "format": "@", "width": 16},
                                     {"field": f"{v}__gap_cause", "label": f"Causa da ausência [{v}]", "format": "@", "width": 30}]
        sheets.append(sheet)
    sheets.append({"name": "Lacunas", "source": "lacunas_taxonomia.parquet", "columns": [
        {"field": "variable", "label": "Variável", "format": "@", "width": 30}, {"field": "gap_state", "label": "Estado", "format": "@", "width": 12},
        {"field": "primary_cause", "label": "Causa principal", "format": "@", "width": 38}, {"field": "quarter", "label": "Trimestre", "format": "0", "width": 10},
        {"field": "cells", "label": "Células", "format": "0", "width": 10}, {"field": "companies", "label": "Companhias", "format": "0", "width": 12}]})
    sheets.append({"name": "Comparação", "source": "comparacao_v9.parquet", "columns": [
        {"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
        {"field": "available_v9", "label": "Disponíveis v9", "format": "0", "width": 14},
        {"field": "available_v10a", "label": "Disponíveis v10a", "format": "0", "width": 15}, {"field": "available", "label": "Disponíveis v10b", "format": "0", "width": 15},
        {"field": "ganho", "label": "Ganho sobre v9", "format": "0", "width": 14}, {"field": "lacunas_internas_v9", "label": "Lacunas internas v9", "format": "0", "width": 18},
        {"field": "lacunas_internas_v10a", "label": "Lacunas internas v10a", "format": "0", "width": 19}, {"field": "lacunas_internas_v10b", "label": "Lacunas internas v10b", "format": "0", "width": 19}]})
    cfg["sheets"] = sheets
    missing = [c["field"] for s in sheets if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    assert not missing, missing
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v10b", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height,
                "companies": panel["company_id"].n_unique(), "columns": panel.width,
                "inputs": {"painel_v9": compute_file_sha256(V9 / "painel_fundamentos.parquet"),
                           "run_manifest": compute_file_sha256(RUN / "manifest.json"),
                           "lacunas_celulas": compute_file_sha256(GAPS / "celulas.parquet")},
                "code": {p: compute_file_sha256(ROOT / p) for p in ["marketdata/services/panel_delivery.py", "marketdata/services/gap_diagnostics.py", str(Path(__file__).relative_to(ROOT))]},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}},
                "internal_gaps": {"v9_core_variables": before.filter(pl.col("gap_state") == "internal").height,
                                  "v10b_same_variables": cells.filter((pl.col("gap_state") == "internal") & pl.col("variable").is_in(before["variable"].unique().implode())).height,
                                  "v10b_unmapped": cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure").len().to_dicts() if gate.height else []}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(manifest["internal_gaps"] | {"gate": manifest["gate_failures"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
