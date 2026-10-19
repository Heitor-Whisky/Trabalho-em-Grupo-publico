"""Levantamento reproduzível dos gaps da v13 (19/10/2026): cada grupo de ausência com contagem, exemplos, a regra que o controla e a
classificação (justificada, erro, escolha).

Executar da raiz: python data/audits/avaliacao_gaps_v13_20261019/levantar_gaps.py
Lê (só leitura): observacoes_auditadas e filtros_perdas da base v13, painel_formacao da formação v13, celulas das lacunas finais do PIT
v13 e o painel largo v13. Nenhum painel longo é lido inteiro. Saídas: gaps_por_grupo.csv, funil_v13.csv, quase_liquidez.csv,
zeros_marcador.csv e resumo_levantamento.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
BASE = ROOT / "data/exports/mestrado_didatico_v13_20261018"
FORM = ROOT / "data/audits/formacao_v13_20261018/resultado/painel_formacao.parquet"
CELLS = ROOT / "data/audits/v13_20261018/pit/lacunas_final/celulas.parquet"
WIDE = ROOT / "data/exports/v13_20261018/painel_fundamentos.parquet"
LIQ = {"no_listed_candidate", "no_provider_price_series", "liquidity_history_incomplete", "liquidity_below_threshold", "invalid_liquidity_timing"}
RET = {"return_suspended", "instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed"}
FEAT = {"core_internal_gap_in_feature", "missing_or_invalid_feature", "feature_not_known_at_signal", "mixed_scope_feature", "invalid_denominator",
        "inconsistent_feature_components"}


def family(reasons):
    fam = set()
    for r in (list(reasons) if reasons is not None else []):
        fam.add("liquidez" if r in LIQ else "retorno" if r in RET else "feature" if r in FEAT else "maturacao" if r == "insufficient_prior_history"
                else "periodo" if r == "fora_do_periodo_confiavel_da_companhia" else r)
    return "+".join(sorted(fam))


def main():
    cols = ["company_id", "name", "formation_date", "reference_date", "included_main", "exclusion_reasons", "primary_exclusion", "selection_reason",
            "presence", "coverage_fraction", "full_history", "return_status_3m", "prior_eligible_formations", "roa_pct", "roa_pct_available_from",
            "roa_pct_known_at_signal", "assets_average", "complete_ampliado", "complete_mercado", "mom_12_1", "beta_capm", "beta_months", "market_value",
            "bm", "revenue_growth_pct", "cfo_assets_pct", "signal_date"]
    o = pl.read_parquet(BASE / "observacoes_auditadas.parquet", columns=[c for c in cols if c in pl.read_parquet_schema(BASE / "observacoes_auditadas.parquet")])
    o = o.with_columns(pl.col("exclusion_reasons").map_elements(family, return_dtype=pl.String).alias("familias"),
                       pl.col("exclusion_reasons").list.len().alias("n_motivos"))
    excl = o.filter(~pl.col("included_main"))
    funnel = pl.read_csv(BASE / "filtros_perdas.csv")
    funnel.write_csv(O / "funil_v13.csv")
    rows = []

    def add(grupo, n, companhias, avaliacao, acao, regra, exemplos):
        rows.append({"grupo": grupo, "linhas_ou_celulas": n, "companhias": companhias, "avaliacao": avaliacao, "acao": acao, "regra": regra,
                     "exemplos": exemplos})

    def ex(d, k=4):
        return "; ".join(f"{r['name'][:28]} {str(r['formation_date'])[:10]}" for r in d.head(k).iter_rows(named=True))

    # base funnel groups (primary exclusion)
    for step, aval, acao, regra in [
        ("no_listed_candidate", "real: antes do IPO, depois da deslistagem ou sem negócio entre intervalos", "justificada; corrigir fim de cobertura 2025-12-30",
         "instrument_candidates.normalize_candidates (coverage_end, listed_tolerance_days)"),
        ("liquidity_below_threshold", "presença real pela B3 (sem artefato do Yahoo)", "decisão do pesquisador: presença 0,90", "estimation_preparation.py:516; formation_panel.yahoo_liquidity"),
        ("liquidity_history_incomplete", "IPOs com menos de 12 meses; parte líquida na janela disponível", "decisão: 6 meses; corrigir rótulo e censura de 2011",
         "formation_panel.yahoo_liquidity (full_history); estimation_preparation.py:565"),
        ("insufficient_prior_history", "regra de desenho (4 formações elegíveis anteriores)", "decisão: fora da principal (cenário)", "estimation_preparation.py:585-602"),
        ("missing_or_invalid_feature", "sobretudo ativo do ano anterior ausente (2011 T1-T3, sem ITR de 2010; troca de escopo)", "justificada; parte pela hipótese de escopo",
         "quarterly_research.py:365 (assets t-4); scope_policy_v12"),
        ("feature_not_known_at_signal", "ROA conhecido depois da formação (versão 1 do documento só nos metadados da CVM)", "justificada", "estimation_preparation.py:437-441"),
        ("endpoint_not_observed", "ponta sem negócio no Yahoo nem na B3 no pregão", "mantida; cenário com tolerância", "formation_panel.build_returns; estimation_preparation.py:574"),
        ("return_suspended", "eventos sem ajuste confiável (E10, E17c, E08)", "justificada", "inputs.return_corrections"),
        ("instrument_or_return_unavailable", "fecho ausente na ponta (deslistagem) ou quebra de ajuste na série B3", "deslistagem justificada; quebras: corrigir eventos com evidência",
         "formation_panel.build_returns (adjustment_break_in_window)"),
        ("fora_do_periodo_confiavel_da_companhia", "identidade do emissor (Smiles, PRIO Forte, Atom/Fictor)", "justificada", "company_periods"),
        ("ambiguous_reference", "data de referência ambígua (lista pendente desde a v11.3)", "verificar", "ambiguous_references"),
        ("mixed_scope_feature", "ROA com escopos misturados (TIM, Armac)", "justificada", "exclude_mixed_scope_features")]:
        d = excl.filter(pl.col("primary_exclusion") == step)
        add(f"base:{step}", d.height, d["company_id"].n_unique(), aval, acao, regra, ex(d))
    single = excl.filter(pl.col("n_motivos") == 1).group_by(pl.col("exclusion_reasons").list.first().alias("motivo")).agg(pl.len(), pl.col("company_id").n_unique())
    # liquidity near miss
    f = pl.read_parquet(FORM, columns=["company_id", "formation_date", "selection_reason", "presence", "coverage_fraction", "full_history"])
    near = o.filter((pl.col("selection_reason") == "below_threshold") & (pl.col("presence") >= 0.90) & (pl.col("presence") < 0.95)
                    & pl.col("full_history").fill_null(False))
    near.select("company_id", "name", "formation_date", "presence", "coverage_fraction", "familias").sort("company_id", "formation_date").write_csv(O / "quase_liquidez.csv")
    add("formacao:presenca_0_90_a_0_95", near.height, near["company_id"].n_unique(), "presença real entre 90% e 95%", "decisão: limite 0,90",
        "instrument_policy.minimum_presence", ex(near))
    short = o.filter((pl.col("selection_reason") == "history_incomplete") & (pl.col("presence") >= 0.95) & (pl.col("coverage_fraction") >= 1))
    add("formacao:historico_incompleto_liquido", short.height, short["company_id"].n_unique(), "IPO líquido na janela disponível", "decisão: 6 meses",
        "full_history", ex(short))
    jsl = o.filter((pl.col("company_id") == "BR_CVM_022020") & ~pl.col("included_main"))
    add("formacao:JSL_sem_cobertura_yahoo", jsl.height, 1, "erro: JSLG3.SA só começa em 2020-09; JSLG3.B3 existe e não foi ligada", "correção (série B3)",
        "inputs.supplementary_prices", ex(jsl))
    brk = o.filter(pl.col("return_status_3m") == "adjustment_break_in_window")
    add("formacao:quebra_de_ajuste_serie_b3", brk.height, brk["company_id"].n_unique(), "eventos não registrados na série B3 (JBS e outros)",
        "correção com evidência dos eventos", "series_b3 (eventos)", ex(brk))
    # market set
    b = o.filter(pl.col("included_main"))
    for v, aval in [("bm", "PL <= 0 (convenção Fama-French) ou valor de mercado ausente"), ("mom_12_1", "série B3 com quebra ou janela corrigida restrita"),
                    ("beta_capm", "menos de 24 meses (antecessoras não emendadas)"), ("market_value", "capitalização documental ausente")]:
        d = b.filter(pl.col(v).is_null())
        add(f"mercado:{v}_nulo", d.height, d["company_id"].n_unique(), aval, "justificada salvo correções da série B3", "market_signals", ex(d))
    # accounting cells
    cells = pl.read_parquet(CELLS, columns=["company_id", "reference_date", "variable", "gap_state", "primary_cause"])
    for v in ["net_income_total_ttm", "cfo_ttm"]:
        for cause, n in cells.filter((pl.col("variable") == v) & pl.col("primary_cause").is_not_null()).group_by("primary_cause").len().sort("len", descending=True).head(8).iter_rows():
            add(f"painel:{v}:{cause}", n, None, "ver relatório", "", "gap_diagnostics.CAUSES", "")
    # zero placeholders in prior-year assets and same-document comparative revenue
    w = pl.read_parquet(WIDE, columns=["company_id", "reference_date", "assets_prior_year_at_current_cutoff", "revenue_ytd_same_doc_prior_year", "revenue_ytd_same_doc"])
    z = w.filter((pl.col("assets_prior_year_at_current_cutoff") == 0) | (pl.col("revenue_ytd_same_doc_prior_year") == 0))
    w2 = w.select("company_id", pl.col("reference_date"), pl.col("revenue_ytd_same_doc").alias("receita_original"))
    z = z.with_columns((pl.col("reference_date").str.slice(0, 4).cast(pl.Int32) - 1).cast(pl.String).alias("_y"), pl.col("reference_date").str.slice(4).alias("_md"))
    z = z.join(w2.with_columns(pl.col("reference_date").str.slice(0, 4).alias("_y"), pl.col("reference_date").str.slice(4).alias("_md")).drop("reference_date"),
               on=["company_id", "_y", "_md"], how="left").drop("_y", "_md")
    z.write_csv(O / "zeros_marcador.csv")
    za = z.filter(pl.col("assets_prior_year_at_current_cutoff") == 0).height
    zr = z.filter((pl.col("revenue_ytd_same_doc_prior_year") == 0) & (pl.col("receita_original").fill_null(0) != 0)).height
    add("painel:zero_marcador_ativo_ano_anterior", za, None, "erro: ativo comparativo zero", "correção (restrição do zero)", "accounting_controls", "")
    add("painel:zero_marcador_receita_comparativa", zr, None, "erro: receita comparativa zero com receita original não nula", "correção (restrição do zero)",
        "accounting_controls", "")
    t = pl.DataFrame(rows, infer_schema_length=None)
    t.write_csv(O / "gaps_por_grupo.csv")
    summary = {"base": {"linhas": int(b.height), "excluidas": int(excl.height)}, "um_motivo_so": dict(single.select("motivo", "len").iter_rows()),
               "familias": dict(excl.group_by("familias").len().sort("len", descending=True).head(12).iter_rows()),
               "prior_eligible_dos_excluidos_por_maturacao": dict(excl.filter(pl.col("primary_exclusion") == "insufficient_prior_history")
                                                                  .group_by("prior_eligible_formations").len().sort("prior_eligible_formations").iter_rows()),
               "grupos": len(rows)}
    (O / "resumo_levantamento.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    print(t.select("grupo", "linhas_ou_celulas", "companhias"))


if __name__ == "__main__":
    main()
