"""Entrega v10d: painel PIT (rodada v10d) + variante reapresentada (rodada v10d) + ICPC 09 (v10c).

Executar da raiz: python data/exports/v10d_20261001/entregar.py
Não recalcula fórmulas: lê os runs reintegrados e os diagnósticos de lacunas.
Variáveis que a v10d não deveria mudar são conferidas contra a v10b (assert).
"""
from datetime import datetime, timezone
import json
from pathlib import Path

import polars as pl

from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, quarter_end
from marketdata.services.gap_diagnostics import panel_flags
from marketdata.services.panel_delivery import _derived_columns, build_panel, write_delivery
from marketdata.utils.files import compute_file_sha256

O = Path(__file__).resolve().parent
ROOT = O.parents[2]
V10B, V10C = ROOT / "data/exports/v10b_20260930", ROOT / "data/exports/v10c_20261001"
AUDIT = ROOT / "data/audits/v10d_20261001"
PIT, RESTATED = AUDIT / "pit_completo/reintegrado", AUDIT / "restated_completo/reintegrado"
PIT_GAPS, RESTATED_GAPS = AUDIT / "pit_completo/lacunas_final", AUDIT / "restated_completo/lacunas"
ICPC09 = ROOT / "data/audits/v10c_20261001/icpc09_completo/regeneracao"
DOCS = ROOT / "data/audits/v10b_20260930/documents_v10b.parquet"
KEY = ["company_id", "reference_date"]
GROWTH = ["revenue", "ebit", "net_income_total", "cfo"]
# Variáveis que as regras da v10d alteram por desenho (D&A/EBITDA, Capex/FCL, arrendamentos e derivados).
EXPECTED_CHANGES = ("dda_", "ebitda", "capex", "fcf", "lease", "gross_debt_with", "gross_debt_without", "net_debt_with", "net_debt_without",
                    "net_debt_ebitda", "invested_capital", "roic", "nopat")
RESTATED_VARS = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "net_income_owners_quarter", "cfo_quarter",
                 "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm",
                 "revenue_ttm_yoy", "ebit_ttm_yoy", "net_income_total_ttm_yoy", "cfo_ttm_yoy",
                 "revenue_ttm_yoy_panel", "ebit_ttm_yoy_panel", "net_income_total_ttm_yoy_panel", "cfo_ttm_yoy_panel",
                 "assets", "equity_total", "financial_debt_identified", "net_debt_identified", "net_debt_without_leases",
                 "lease_liabilities_identified", "ebitda_ttm", "ebitda_estimated_ttm", "capex_ttm", "capex_extended_ttm", "fcf_ttm"]
RATIOS = {v for v in RESTATED_VARS if "yoy" in v}
NAMES = {"revenue": "receita", "ebit": "EBIT", "net_income_total": "lucro líquido total", "cfo": "FCO"}
LABELS = {
    "ebit_ttm_yoy": "Crescimento do EBIT TTM no corte (base verificada)",
    "net_income_total_ttm_yoy": "Crescimento do lucro líquido total TTM no corte (base verificada)",
    "cfo_ttm_yoy": "Crescimento do FCO TTM no corte (base verificada)",
    "lease_liabilities_identified": "Passivo de arrendamento (dentro e fora da dívida)",
    "net_debt_without_leases": "Dívida líquida sem arrendamentos",
    "gross_debt_without_leases": "Dívida financeira bruta sem arrendamentos",
    "lease_outside": "Arrendamento fora das linhas de empréstimo",
    "lease_inside": "Arrendamento dentro das linhas de empréstimo",
    "capex_extended_ttm": "Capex ampliado TTM (imobilizado + intangível + propriedade para investimento + biológicos + ativos de contrato)",
    "capex_extended_quarter": "Capex ampliado do trimestre",
}
for v, name in NAMES.items():
    for window, text in [("quarter", "do trimestre"), ("ytd", "acumulado no ano")]:
        LABELS[f"{v}_{window}_yoy_same_doc"] = f"Crescimento {text} — {name}, no mesmo documento"
        LABELS[f"{v}_{window}_same_doc"] = f"{name.capitalize()} {text} (documento da observação)"
        LABELS[f"{v}_{window}_same_doc_prior_year"] = f"{name.capitalize()} {text} do ano anterior (comparativo do mesmo documento)"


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


def fiscal_columns(panel):
    """lease_regime (CPC 06 R1 × IFRS 16) e janela de adoção de normas para crescimentos, pelo ano fiscal da companhia."""
    docs = pl.read_parquet(DOCS).filter(pl.col("document_type") == "DFP").select("company_id", pl.col("reference_date").cast(pl.String).str.slice(5, 2).cast(pl.Int32).alias("m"))
    fye = docs.group_by("company_id").agg(pl.col("m").mode().first().alias("fye"))
    panel = panel.join(fye, on="company_id", how="left").with_columns(pl.col("fye").fill_null(12))

    def adoption(year):
        # Primeiro início de exercício em ou após 1º de janeiro do ano da norma.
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


def hypothesis_labels(panel):
    """Rótulos por célula das hipóteses da v10d (lidas da linhagem do run PIT)."""
    rules = {"ebitda_ttm": ("dda_scope", "dva_dda_scope_confirmed_by_dfc_addback", "confirmado_pela_dfc", "validado"),
             "ebitda_quarter": ("dda_scope", "dva_dda_scope_confirmed_by_dfc_addback", "confirmado_pela_dfc", "validado"),
             "capex_ttm": ("intangible", "no_intangible_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
             "capex_quarter": ("intangible", "no_intangible_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
             "capex_extended_ttm": ("extended_items", "no_extended_capex_line_in_document_window_assumed_zero", "zero_por_ausencia_de_linha", "reportado"),
             "lease_liabilities_identified": ("outside", "no_lease_line_outside_debt_in_document_assumed_zero", "zero_por_ausencia_de_linha", "reportado")}
    lineage = pl.scan_parquet(PIT / "analytical_long.parquet").filter(pl.col("variable").is_in(list(rules)) & pl.col("value").is_not_null()).select(
        KEY + ["variable", "hypotheses_json"]).collect(engine="streaming")
    for variable, (suffix, marker, yes, no) in rules.items():
        part = lineage.filter(pl.col("variable") == variable).select(
            KEY + [pl.when(pl.col("hypotheses_json").str.contains(marker, literal=True)).then(pl.lit(yes)).otherwise(pl.lit(no)).alias(f"{variable}__{suffix}")])
        panel = panel.join(part, on=KEY, how="left", validate="1:1")
    return panel


def growth_columns(panel, restated_wide):
    """Para receita, EBIT, lucro e FCO: crescimento em base única, alerta de base no painel reapresentado e ano anterior reapresentado no painel PIT."""
    prior = {d: quarter_end(d, -4) for d in panel["reference_date"].unique()}
    panel = panel.with_columns(pl.col("reference_date").replace_strict(prior).alias("_prior"))
    pit_prior = panel.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_pit_{v}") for v in GROWTH])
    restated_prior = restated_wide.select("company_id", pl.col("reference_date").alias("_prior"), *[pl.col(f"{v}_ttm").alias(f"_restated_{v}") for v in GROWTH])
    panel = panel.join(pit_prior, on=["company_id", "_prior"], how="left", validate="m:1").join(
        restated_prior, on=["company_id", "_prior"], how="left", validate="m:1").with_columns(
        [pl.when(pl.col(f"{v}_ttm_yoy_panel").is_not_null() & pl.col(f"_restated_{v}").is_not_null() & pl.col(f"_pit_{v}").is_not_null())
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")).abs() > 4000).alias(f"{v}_ttm_yoy_panel__prior_restated") for v in GROWTH]).with_columns(
        [pl.when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") == False).then(0.0)
         .when(pl.col(f"{v}_ttm_yoy_panel__prior_restated") & (pl.col(f"_pit_{v}") != 0))
         .then((pl.col(f"_restated_{v}") - pl.col(f"_pit_{v}")) / pl.col(f"_pit_{v}").abs()).alias(f"{v}_ttm_yoy_panel__prior_restatement_pct") for v in GROWTH])
    late = late_refilings()
    names = [f"{v}_ttm_yoy" for v in GROWTH] + [f"{v}_ttm_yoy_panel" for v in GROWTH]
    lineage = pl.scan_parquet(RESTATED / "analytical_long.parquet").filter(pl.col("variable").is_in(names) & pl.col("value").is_not_null()).select(
        KEY + ["variable", "component_documents", "yoy_basis_alert"]).collect(engine="streaming")
    summary = []
    for v in GROWTH:
        restated_late = lineage.filter(pl.col("variable") == f"{v}_ttm_yoy").select(
            KEY + [pl.col("component_documents").list.eval(pl.element().is_in(late)).list.any().alias("_late")])
        alert = lineage.filter(pl.col("variable") == f"{v}_ttm_yoy_panel").select(
            KEY + [pl.col("yoy_basis_alert").list.join(";").replace("", None).alias(f"{v}_ttm_yoy_panel_restated__basis_alert")])
        panel = panel.join(restated_late, on=KEY, how="left", validate="1:1").join(alert, on=KEY, how="left", validate="1:1")
        restated, pit = pl.col(f"{v}_ttm_yoy_restated"), pl.col(f"{v}_ttm_yoy")
        late_conflict = pl.col("_late").fill_null(False) & (pit.is_null() | ((restated - pit).abs() > 1e-6))
        restated_ok, pit_ok = restated.is_not_null() & ~late_conflict, pit.is_not_null()
        column = f"{v}_ttm_yoy_single_basis"
        panel = panel.with_columns(
            pl.when(restated_ok).then(restated).when(pit_ok).then(pit).alias(column),
            pl.when(restated_ok).then(pl.lit("reapresentada")).when(pit_ok).then(pl.lit("original_no_corte")).alias(column + "__basis"),
            pl.when(restated_ok | ~pit_ok).then(None).when(restated.is_not_null()).then(pl.lit("reapresentacao_tardia_do_documento"))
            .otherwise(pl.lit("reapresentado_sem_base_verificada")).alias(column + "__fallback_reason")).drop("_late")
        summary.append(panel.group_by(pl.col(column + "__basis").alias("classe"), pl.col(column + "__fallback_reason").alias("detalhe")).len()
                       .with_columns(pl.lit(column).alias("variavel")))
        summary.append(panel.filter(pl.col(f"{v}_ttm_yoy_panel__prior_restated").is_not_null()).group_by(
            pl.col(f"{v}_ttm_yoy_panel__prior_restated").cast(pl.String).alias("classe")).len().with_columns(
            pl.lit(None, pl.String).alias("detalhe"), pl.lit(f"{v}_ttm_yoy_panel__prior_restated").alias("variavel")))
    panel = panel.drop([c for c in panel.columns if c.startswith("_")])
    return panel, pl.concat(summary, how="diagonal").select("variavel", "classe", "detalhe", "len").sort("variavel", "classe", "detalhe"), len(late)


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


def compare_restated(panel, restated_cells, pit_cells):
    long = [panel.select(KEY + [pl.lit(v).alias("variable"), pl.col(v).alias("pit"), pl.col(v + "_restated").alias("restated")])
            for v in RESTATED_VARS if v in panel.columns and v + "_restated" in panel.columns]
    cmp = pl.concat(long).with_columns((pl.col("restated") - pl.col("pit")).alias("diferenca")).with_columns(
        pl.when(pl.col("pit").is_null() & pl.col("restated").is_null()).then(pl.lit("ambos_nulos"))
        .when(pl.col("pit").is_null()).then(pl.lit("so_reapresentado"))
        .when(pl.col("restated").is_null()).then(pl.lit("so_pit"))
        .when(pl.col("variable").is_in(sorted(RATIOS)) & ((pl.col("diferenca").abs() / pl.col("pit").abs().clip(lower_bound=1e-12)) <= 1e-9)).then(pl.lit("igual"))
        .when(~pl.col("variable").is_in(sorted(RATIOS)) & (pl.col("diferenca").abs() <= 4000)).then(pl.lit("igual"))
        .otherwise(pl.lit("reapresentado")).alias("classe"))
    lineage = pl.scan_parquet(RESTATED / "analytical_long.parquet").filter(pl.col("variable").is_in(RESTATED_VARS)).select(
        KEY + ["variable", pl.col("result_available_from").alias("restated_available_from"), pl.col("component_documents").alias("restated_documents")]).collect(engine="streaming")
    cmp = cmp.join(lineage, on=KEY + ["variable"], how="left", validate="1:1")
    summary = cmp.group_by("variable").agg(
        *[(pl.col("classe") == c).sum().alias(c) for c in ["igual", "reapresentado", "so_pit", "so_reapresentado", "ambos_nulos"]],
        (pl.col("diferenca").abs() / pl.col("pit").abs()).filter(pl.col("classe") == "reapresentado").median().alias("mediana_diferenca_relativa")).sort("variable")
    internal = lambda c, n: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(n)
    available = lambda c, n: c.filter(pl.col("gap_state") == "available").group_by("variable").len(n)
    # Mesmas chaves do painel PIT; as chaves extras do reapresentado (2010 e comparativos) ficam fora.
    common = restated_cells.join(pit_cells.select("company_id", "reference_date", "variable"), on=["company_id", "reference_date", "variable"], how="semi")
    summary = summary.join(internal(pit_cells, "lacunas_internas_pit"), on="variable", how="left").join(
        internal(common, "lacunas_internas_reapresentado"), on="variable", how="left").join(
        available(pit_cells, "disponiveis_pit"), on="variable", how="left").join(available(common, "disponiveis_reapresentado"), on="variable", how="left")
    return cmp, summary


def main():
    v10b = pl.read_parquet(V10B / "painel_fundamentos.parquet")
    pit_cells = pl.read_parquet(PIT_GAPS / "celulas.parquet")
    # A base fixa só o universo de chaves e as colunas externas; sinalizações são recalculadas.
    base = v10b.drop(sorted(_derived_columns(v10b)))
    panel, late = build_panel(base, PIT, pit_cells)
    assert panel.height == v10b.height == 14106 and panel["company_id"].n_unique() == 277
    # Variáveis que a v10d não deveria alterar: idênticas à v10b.
    unchanged = [c for c in v10b.columns if c in panel.columns and not c.startswith(EXPECTED_CHANGES) and v10b.schema[c].is_numeric()
                 and "__" not in c and c not in {"core_internal_gap_count", "net_debt"}]  # net_debt = apelido de net_debt_with_leases
    joined = v10b.select(KEY + unchanged).join(panel.select(KEY + unchanged), on=KEY, suffix="_v10d", validate="1:1")
    drift = {c: joined.filter((pl.col(c).is_null() != pl.col(c + "_v10d").is_null()) | ((pl.col(c) - pl.col(c + "_v10d")).abs() > 1e-6)).height for c in unchanged}
    drift = {c: n for c, n in drift.items() if n}
    assert not drift, f"Variáveis PIT alteradas sem previsão: {drift}"
    restated_wide = pl.read_parquet(RESTATED / "analytical_wide.parquet")
    restated_cells = pl.read_parquet(RESTATED_GAPS / "celulas.parquet")
    names = v10b.select("company_id", "name").unique("company_id")
    restated_panel = names.join(restated_wide, on="company_id", how="right").join(panel_flags(restated_cells), on=KEY, how="left").with_columns(
        pl.lit("as_restated").alias("vintage")).sort(KEY)
    save("painel_reapresentado", restated_panel)
    extra = restated_wide.select(KEY + [pl.col(v).alias(v + "_restated") for v in RESTATED_VARS if v in restated_wide.columns])
    icpc = pl.read_parquet(ICPC09 / "analytical_wide.parquet").select(KEY + [
        pl.col("net_income_total_quarter").alias("net_income_owners_icpc09_quarter"), pl.col("net_income_total_ttm").alias("net_income_owners_icpc09_ttm")])
    panel = panel.join(extra, on=KEY, how="left", validate="1:1").join(icpc, on=KEY, how="left", validate="1:1").with_columns(
        agreement(pl.col("net_income_owners_icpc09_quarter"), pl.col("net_income_owners_quarter")).alias("icpc09_agreement_quarter"),
        agreement(pl.col("net_income_owners_icpc09_ttm"), pl.col("net_income_owners_ttm")).alias("icpc09_agreement_ttm"))
    panel, growth_summary, late_count = growth_columns(panel, restated_wide)
    panel = hypothesis_labels(fiscal_columns(panel))
    assert panel.height == 14106
    hashes = write_delivery(panel, O)
    save("disponibilidade_temporal", late)
    values = pl.scan_parquet(PIT / "analytical_long.parquet").select(KEY + ["variable", "value", "result_known_at_observation_cutoff"]).collect(engine="streaming")
    cov = coverage(values, panel)
    save("cobertura_variavel", cov)
    v10bcov = pl.read_parquet(V10B / "cobertura_variavel.parquet").select("variable", "scenario", pl.col("available").alias("available_v10b"))
    internal = lambda c, name: c.filter(pl.col("gap_state") == "internal").group_by("variable").len(name)
    v10b_cells = pl.read_parquet(ROOT / "data/audits/v10b_20260930/completo2/lacunas_final/celulas.parquet")
    comp = cov.join(v10bcov, on=["variable", "scenario"], how="left").with_columns((pl.col("available") - pl.col("available_v10b")).alias("ganho_sobre_v10b")).join(
        internal(v10b_cells, "lacunas_internas_v10b").join(internal(pit_cells, "lacunas_internas_v10d"), on="variable", how="full", coalesce=True),
        on="variable", how="left")
    save("comparacao_v10b", comp.sort("scenario", "variable"))
    save("lacunas_taxonomia", pl.read_parquet(PIT_GAPS / "taxonomia.parquet"))
    save("lacunas_internas", pit_cells.filter(pl.col("gap_state") == "internal"))
    gate = pl.read_parquet(PIT_GAPS / "trava.parquet") if (PIT_GAPS / "trava.parquet").exists() else pl.DataFrame()
    save("trava_vs_v10b", gate)
    cmp, summary = compare_restated(panel, restated_cells, pit_cells)
    save("pit_vs_reapresentado", cmp)
    save("pit_vs_reapresentado_resumo", summary)
    icpc_summary = pl.concat([panel.group_by(pl.col(f"icpc09_agreement_{w}").alias("classe")).len().with_columns(pl.lit(label).alias("janela"))
                              for w, label in [("quarter", "trimestre"), ("ttm", "ttm")]])
    save("icpc09_concordancia", icpc_summary)
    save("crescimento_base_unica_resumo", growth_summary)
    # Dicionário: v10b + variáveis e colunas novas.
    dic = pl.read_parquet(V10B / "dicionario.parquet")
    new_rows = [{"variable": v, "label": label, "period": None, "unit": "razão adimensional (base 1)" if "yoy" in v else "R$",
                 "definition": label + ".", "formula": None, "restriction_note": None, "alias_of": None}
                for v, label in LABELS.items() if v in panel.columns and v not in dic["variable"].to_list()]
    notes = [("<var>_restated", "Valor reapresentado (o mais recente publicado para a mesma janela, corte 24/08/2026)", "Nunca para prever retornos; ver result_available_from na linhagem."),
             ("<var>_ttm_yoy_single_basis (+ __basis, __fallback_reason)", "Crescimento TTM em base única (receita, EBIT, lucro total, FCO)",
              "Reapresentado com base verificada; senão o crescimento no corte do PIT, na base do documento da época. Nunca divide níveis de bases diferentes."),
             ("<var>_ttm_yoy_panel__prior_restated / __prior_restatement_pct", "Ano anterior do crescimento entre observações reapresentado depois",
              "Quando verdadeiro, o crescimento do painel pode misturar bases."),
             ("<var>_ttm_yoy_panel_restated__basis_alert", "Motivo pelo qual a base do crescimento reapresentado não foi verificada", "Vazio = base verificada."),
             ("ebitda_ttm__dda_scope / ebitda_quarter__dda_scope", "Como o escopo do D&A foi validado",
              "validado = regras estritas; confirmado_pela_dfc = D&A da DVA igual ao da DFC com receita de construção própria (7.01.03) não nula (hipótese rotulada)."),
             ("capex_ttm__intangible / capex_quarter__intangible", "Origem do intangível no Capex", "zero_por_ausencia_de_linha = nenhuma linha de intangível no grupo de investimentos do documento (hipótese rotulada)."),
             ("capex_extended_ttm__extended_items", "Origem dos itens do Capex ampliado", "zero_por_ausencia_de_linha = nenhuma linha de propriedade para investimento, biológico ou ativo de contrato no documento."),
             ("lease_liabilities_identified__outside", "Origem do arrendamento fora da dívida", "zero_por_ausencia_de_linha = nenhuma linha de arrendamento no passivo fora de empréstimos (hipótese rotulada)."),
             ("lease_regime", "Regime de arrendamento do exercício", "cpc06_r1_arrendamento_financeiro (antes do IFRS 16) ou ifrs16_todos_arrendamentos."),
             ("growth_standard_adoption_alert", "Crescimento atravessa adoção de norma sem reapresentação obrigatória",
              "ifrs9_ifrs15 (2018) e/ou ifrs16 (2019): comparativos podem não estar reapresentados; vale também para o crescimento no mesmo documento."),
             ("net_income_owners_icpc09_* / icpc09_agreement_*", "Lucro da controladora pelo lucro individual (ICPC 09) e concordância", "Não preenche a coluna oficial.")]
    new_rows += [{"variable": v, "label": label, "period": None, "unit": None, "definition": label + ".", "formula": None, "restriction_note": note, "alias_of": None}
                 for v, label, note in notes]
    save("dicionario", pl.concat([dic, pl.DataFrame(new_rows)], how="diagonal_relaxed"))
    guide = json.loads((V10B / "orientacoes.json").read_text(encoding="utf8"))
    guide[:0] = [
        {"assunto": "O que muda na v10d", "orientacao": "Mesmas 277 companhias e 14.106 observações. Receita, EBIT, lucros, FCO, ativo, PL e dívida identificada são idênticos à v10b. "
         "Ganham cobertura: EBITDA (D&A da DVA aceito quando igual ao D&A da DFC, rotulado em ebitda_ttm__dda_scope), Capex e FCL (catálogo de rótulos v2 e intangível zero quando não há linha, rotulado), "
         "arrendamentos (lease_liabilities_identified) e dívida líquida sem arrendamentos (net_debt_without_leases). Novas: Capex ampliado em coluna separada, crescimentos no corte de EBIT, lucro e FCO, e crescimentos do trimestre e do acumulado no ano no mesmo documento."},
        {"assunto": "PIT e reapresentado", "orientacao": "Colunas principais: valor como publicado na época (point-in-time), para regressões de retorno. Colunas *_restated: valor mais recente publicado para a mesma janela, para níveis comparáveis; nunca para prever retornos. "
         "Para crescimento, use <var>_ttm_yoy_single_basis (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes."},
        {"assunto": "Hipóteses rotuladas", "orientacao": "Toda célula recuperada por hipótese traz o rótulo em coluna própria (__dda_scope, __intangible, __extended_items, __outside) e a hipótese completa na linhagem (hypotheses_json)."}]
    (O / "orientacoes.json").write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf8")
    cfg = json.loads((V10C / "exportacao_documentada.json").read_text(encoding="utf8"))
    cfg["workbook"] = "../../../PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx"
    for sheet in cfg["sheets"]:
        if sheet["name"] == "Como usar":
            sheet["source"] = "orientacoes.json"
        elif sheet["name"] == "Painel":
            sheet["source"] = "painel_fundamentos.parquet"
            present = {c["field"] for c in sheet["columns"]}
            sheet["columns"] = [c for c in sheet["columns"] if c["field"] in panel.columns]
            for c in sheet["columns"]:
                if c["field"] == "revenue_ttm_yoy_restated":
                    c["label"] = "Crescimento da receita no corte (base verificada) — reapresentado [revenue_ttm_yoy_restated]"
            add = []
            for v in panel.columns:
                if v in present:
                    continue
                if v.endswith("_restated") and v[:-9] in RESTATED_VARS:
                    base = v[:-9]
                    add.append({"field": v, "label": f"{LABELS.get(base, base)} — reapresentado [{v}]", "format": "0.00%" if base in RATIOS else "#,##0.00;[Red](#,##0.00)", "width": 27})
                elif v in LABELS:
                    add.append({"field": v, "label": f"{LABELS[v]} [{v}]", "format": "0.00%" if "yoy" in v else "#,##0.00;[Red](#,##0.00)", "width": 27})
                elif v.endswith(("_single_basis",)) or v.endswith("__prior_restatement_pct"):
                    add.append({"field": v, "label": v.replace("_", " ") + f" [{v}]", "format": "0.00%", "width": 22})
                elif "__" in v and not v.rsplit("__", 1)[1] in {"gap_operand", "route_class"} or v in {"lease_regime", "growth_standard_adoption_alert"}:
                    add.append({"field": v, "label": v.replace("__", " — ").replace("_", " ") + f" [{v}]", "format": "General" if v.endswith("prior_restated") else "@", "width": 22})
            sheet["columns"] += add
        elif not Path(sheet["source"]).is_absolute() and sheet["source"].startswith("../v10b_20260930/"):
            sheet["source"] = sheet["source"].split("/", 2)[-1]
        if sheet["name"] == "Comparação":
            sheet["source"] = "comparacao_v10b.parquet"
            sheet["columns"] = [{"field": "scenario", "label": "Cenário", "format": "@", "width": 26}, {"field": "variable", "label": "Variável", "format": "@", "width": 34},
                                {"field": "available_v10b", "label": "Disponíveis v10b", "format": "0", "width": 15}, {"field": "available", "label": "Disponíveis v10d", "format": "0", "width": 15},
                                {"field": "ganho_sobre_v10b", "label": "Ganho sobre v10b", "format": "0", "width": 15},
                                {"field": "lacunas_internas_v10b", "label": "Lacunas internas v10b", "format": "0", "width": 19},
                                {"field": "lacunas_internas_v10d", "label": "Lacunas internas v10d", "format": "0", "width": 19}]
        if sheet["name"] == "PIT x reapresentado":
            sheet["columns"] = [{"field": c, "label": c.replace("_", " "), "format": "0.0%" if c.startswith("mediana") else ("@" if c == "variable" else "0"), "width": 22}
                                for c in summary.columns]
    missing = [c["field"] for s in cfg["sheets"] if s["name"] == "Painel" for c in s["columns"] if c["field"] not in panel.columns]
    assert not missing, missing
    (O / "exportacao_documentada.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    manifest = {"release": "v10d", "created_at": datetime.now(timezone.utc).isoformat(), "rows": panel.height, "companies": panel["company_id"].n_unique(),
                "columns": panel.width, "restated_rows": restated_panel.height, "late_refiled_documents": late_count,
                "inputs": {"painel_v10b": compute_file_sha256(V10B / "painel_fundamentos.parquet"), "pit_manifest": compute_file_sha256(PIT / "manifest.json"),
                           "restated_manifest": compute_file_sha256(RESTATED / "manifest.json"), "icpc09_manifest": compute_file_sha256(ICPC09 / "regeneration_manifest.json"),
                           "lacunas_pit": compute_file_sha256(PIT_GAPS / "celulas.parquet"), "lacunas_reapresentado": compute_file_sha256(RESTATED_GAPS / "celulas.parquet")},
                "code": {p: compute_file_sha256(ROOT / p) for p in ["marketdata/services/panel_delivery.py", "marketdata/services/gap_diagnostics.py", str(Path(__file__).relative_to(ROOT))]},
                "files": {**hashes, **{p.name: compute_file_sha256(p) for p in sorted(O.glob("*.parquet"))}},
                "internal_gaps": {"v10b": v10b_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10d": pit_cells.filter(pl.col("gap_state") == "internal").height,
                                  "v10d_unmapped": pit_cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height},
                "gate_failures": gate.group_by("failure").len().to_dicts() if gate.height else []}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    with pl.Config(tbl_rows=80, tbl_width_chars=220):
        print(json.dumps(manifest["internal_gaps"] | {"gate": manifest["gate_failures"]}, ensure_ascii=False))
        print(comp.filter(pl.col("scenario") == "Base completa", pl.col("ganho_sobre_v10b").fill_null(1) != 0).select("variable", "available_v10b", "available", "ganho_sobre_v10b"))
        print(summary)
        print(growth_summary)


if __name__ == "__main__":
    main()
