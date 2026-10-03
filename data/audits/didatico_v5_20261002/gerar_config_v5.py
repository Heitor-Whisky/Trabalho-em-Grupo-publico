"""Gerador de examples/prepare_didactic_panel_v5*.json (base didática v5).

Executar da raiz. Copiado em 03/10/2026 da pasta de rascunhos da sessão do Claude, antes da limpeza
limpeza_20261003, para preservar a proveniência da configuração versionada.
Gera a versão inicial. A configuração versionada recebeu depois três ajustes, registrados no git:
"return_status_3m" em export_columns, gretl_export.booleans_as_integers = true e horizon_alternatives = [3].
Executá-lo sobrescreve a configuração versionada; use `git diff` para conferir.
"""
import json
from pathlib import Path

v3 = json.loads(Path("examples/prepare_didactic_panel_v3_on_v10b.json").read_text("utf8"))
UNIT = "pontos percentuais"
ROA = [f for f in v3["features"] if f["name"] == "roa_pct"][0]
LN = [f for f in v3["features"] if f["name"] == "ln_assets"][0]
DEBT = dict([f for f in v3["features"] if f["name"] == "debt_assets_pct"][0], required=False)
CFO = dict([f for f in v3["features"] if f["name"] == "cfo_assets_pct"][0], required=False)
EQUITY = {"source": "equity_total", "denominator": "assets", "name": "equity_assets_pct", "transform": "ratio_percent",
          "definition": "Patrimônio líquido total sobre ativo total", "formula": "100 × patrimônio líquido total / ativo total", "unit": UNIT,
          "limitation": "Patrimônio negativo preservado; ativo total precisa ser positivo.", "component_units": {"equity_total": "BRL", "assets": "BRL"}}
GROWTH = {"source": "revenue_ytd_yoy_same_doc", "name": "revenue_growth_pct", "transform": "percent",
          "dependencies": ["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"],
          "definition": "Variação anual da receita líquida acumulada no ano, no mesmo documento",
          "formula": "100 × (receita acumulada no ano / receita acumulada do mesmo período do ano anterior, comparativo do mesmo documento − 1)", "unit": UNIT,
          "limitation": "Mesma base contábil por construção (período atual e comparativo do mesmo arquivo). No 1º trimestre a janela é de três meses. Só definido com comparativo positivo; nulo em caso contrário.",
          "required": False}
GROWTH_TTM = {"source": "revenue_ttm_yoy", "name": "revenue_growth_pct", "transform": "percent",
              "definition": "Variação anual da receita líquida TTM no corte da observação", "formula": "100 × (receita TTM / receita TTM de doze meses antes − 1)", "unit": UNIT,
              "limitation": "Exige base contábil comprovada entre os dois TTM; nulo quando a ponte entre bases não existe.", "required": False}
CASH = {"source": "cash", "denominator": "assets", "name": "cash_assets_pct", "transform": "ratio_percent",
        "definition": "Caixa e equivalentes sobre ativo total", "formula": "100 × caixa e equivalentes / ativo total", "unit": UNIT,
        "limitation": "Conta reportada; zeros são valores divulgados.", "required": False, "component_units": {"cash": "BRL", "assets": "BRL"}}
TURN = {"source": "asset_turnover_ttm", "name": "asset_turnover", "transform": "identity",
        "definition": "Giro do ativo: receita líquida TTM sobre ativo médio", "formula": "receita líquida TTM / ((ativo atual + ativo de doze meses antes) / 2)", "unit": "vezes",
        "limitation": "Razão, não percentual; ativo médio precisa ser positivo.", "required": False}
features = [ROA, EQUITY, LN, CFO, GROWTH, DEBT, CASH, TURN]
basic = ["roa_pct", "equity_assets_pct", "ln_assets"]
expanded = basic + ["cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct"]
sets = {"basico": basic, "ampliado": expanded, "opcional": expanded + ["cash_assets_pct", "asset_turnover"]}
winsor_cols = ["return_future_pct", "roa_pct", "equity_assets_pct", "debt_assets_pct", "revenue_growth_pct", "cfo_assets_pct", "cash_assets_pct", "asset_turnover"]
c = {
    "schema_version": 2,
    "method_version": "didactic-panel-5-common-formation-dates-on-v10d",
    "output": "../data/exports/mestrado_didatico_v5_datas_comuns_20261002",
    "inputs": {"panel": "../data/audits/formacao_v5_20261002/resultado/painel_formacao.parquet",
               "lineage": "../data/audits/didatico_v5_20261002/metadados_v10d.parquet",
               "returns": "../data/audits/formacao_v5_20261002/resultado/retornos_formacao.parquet",
               "universe": v3["inputs"]["universe"], "registry": v3["inputs"]["registry"],
               "previous_sample": "../data/exports/mestrado_didatico_v4_sobre_v10d_20261002/base_principal.parquet"},
    "observation_key": ["company_id", "formation_date"], "signal_column": "formation_date", "horizon_mode": "next_formation_date",
    "endpoint_observed_columns": ["entry_traded_3m", "exit_traded_3m"], "require_endpoints_observed": True, "require_b3_endpoints": False,
    "reference_start": "2011-01-01", "reference_end": "2025-12-31", "assessment_date": "2026-10-02", "market_coverage_end": "2026-10-01",
    "horizon_months": 3, "minimum_presence": 0.95, "minimum_liquidity_coverage": 1.0, "maximum_statement_age_days": 200,
    "exclude_mixed_scope_features": True, "extreme_return_abs_flag": 1.0,
    "minimum_prior_usable_quarters": 4, "evaluation_split": {"construction_end": "2019-12-31"},
    "winsorization": {"quantiles": [0.01, 0.99], "by": "signal_date", "columns": winsor_cols,
                      "use": "explicit estimation columns; originals retained", "scope": "cross-section of each formation date"},
    "estimation_columns": ["return_future_pct_winsor", "roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor",
                           "revenue_growth_pct_winsor", "debt_assets_pct_winsor", "cash_assets_pct_winsor", "asset_turnover_winsor"],
    "positive_denominators": ["assets", "assets_average"], "small_denominator_fields": ["revenue_ttm"], "small_denominator_assets_fraction": 0.001,
    "ambiguous_references": v3["ambiguous_references"],
    "features": features, "feature_sets": sets,
    "internal_gap_policy": {"mode": "exclude", "variables": ["net_income_total_ttm"]},
    "sensitivity_scenarios": [
        ["main", {}],
        ["crescimento_ttm_no_corte", {"features": [ROA, EQUITY, LN, CFO, GROWTH_TTM, DEBT, CASH, TURN]}],
        ["sem_maturacao", {"minimum_prior_usable_quarters": None}],
        ["ampliado_obrigatorio", {"features": [ROA, EQUITY, LN, dict(CFO, required=True), dict(GROWTH, required=True), dict(DEBT, required=True), CASH, TURN]}],
        ["sem_exigencia_negociacao_nos_extremos", {"require_endpoints_observed": False}],
        ["idade_maxima_120_dias", {"maximum_statement_age_days": 120}],
        ["referencias_2012_2024", {"reference_start": "2012-01-01", "reference_end": "2024-12-31"}]],
    "export_columns": ["firm_id", "net_income_total_ttm", "equity_total", "financial_debt_identified", "cash", "cfo_ttm", "revenue_ttm", "assets", "assets_average",
                       "assets_prior_year_at_current_cutoff", "roa_ttm", "cfo_assets_ttm", "asset_turnover_ttm", "revenue_ytd_yoy_same_doc", "revenue_ytd_same_doc",
                       "revenue_ytd_same_doc_prior_year", "revenue_ttm_yoy", "knowledge_date", "cotahist_occurrence_start", "cotahist_occurrence_end",
                       "entry_adjusted_3m", "exit_adjusted_3m"],
}
aliases = {"firm_id": "firm_id", "signal_period_id": "time_id", "company_id": "company_id", "cvm_code": "cvm_code", "name": "company_name", "sector": "sector",
           "formation_date": "formation_date", "reference_date": "ref_date", "knowledge_date": "filing_date", "signal_period": "signal_period",
           "accounting_year": "ref_year", "signal_year": "formation_year", "split": "split", "ticker": "ticker", "provider_symbol": "yahoo_symbol",
           "entry_date": "entry_date", "target_date": "target_date", "exit_date": "exit_date", "horizon_months": "horizon_months",
           "return_raw": "return_raw", "return_future_pct": "ret3m_pct", "return_future_pct_winsor": "ret3m_w",
           "roa_pct": "roa_pct", "roa_pct_winsor": "roa_w", "equity_assets_pct": "eq_assets_pct", "equity_assets_pct_winsor": "eq_assets_w",
           "ln_assets": "ln_assets", "cfo_assets_pct": "cfo_assets_pct", "cfo_assets_pct_winsor": "cfo_assets_w",
           "revenue_growth_pct": "growth_pct", "revenue_growth_pct_winsor": "growth_w", "debt_assets_pct": "debt_assets_pct", "debt_assets_pct_winsor": "debt_assets_w",
           "cash_assets_pct": "cash_assets_pct", "cash_assets_pct_winsor": "cash_assets_w", "asset_turnover": "turnover", "asset_turnover_winsor": "turnover_w",
           "complete_basico": "complete_basic", "complete_ampliado": "complete_expanded", "complete_opcional": "complete_optional",
           "net_income_total_ttm": "net_income_total_ttm", "equity_total": "equity_total", "financial_debt_identified": "financial_debt",
           "cash": "cash", "cfo_ttm": "cfo_ttm", "revenue_ttm": "revenue_ttm", "assets": "assets", "assets_average": "assets_average",
           "entry_adjusted_close": "price_in", "exit_adjusted_close": "price_out", "presence": "presence", "statement_age_days": "statement_age",
           "scope_inherited": "scope_inherited", "instrument_carried_from": "instrument_carried_from", "model_all_known_at_signal": "known_at_signal",
           "model_available_from": "available_from", "endpoints_observed": "endpoints_traded", "return_extreme_review": "extreme_flag",
           "revenue_growth_pct_known_at_signal": "growth_known", "cfo_assets_pct_known_at_signal": "cfo_known", "debt_assets_pct_known_at_signal": "debt_known",
           "cash_assets_pct_known_at_signal": "cash_known", "asset_turnover_known_at_signal": "turnover_known"}
assert len(set(aliases.values())) == len(aliases)
c["gretl_export"] = {"columns": aliases}
drop = {"net_income_total_ttm", "financial_debt_identified", "assets", "assets_average", "assets_prior_year_at_current_cutoff", "roa_ttm", "signal_date"}
c["dictionary"] = [d for d in v3["dictionary"] if d["variable"] not in drop] + [
    {"variable": "formation_date", "definition": "Data de formação: fim do trimestre civil em que a carteira é formada", "unit": "data", "formula": "", "limitation": "A informação usada é a mais recente recebida pela CVM até esta data."},
    {"variable": "signal_date", "definition": "Igual à data de formação", "unit": "data", "formula": "", "limitation": ""},
    {"variable": "knowledge_date", "definition": "Data de recebimento, pela CVM, da demonstração usada", "unit": "data", "formula": "", "limitation": "Sempre anterior ou igual à data de formação."},
    {"variable": "split", "definition": "Divisão temporal fixa: construção até 2019-12-31, teste a partir de 2020", "unit": "categoria", "formula": "", "limitation": "A coluna formation_date permite também a janela crescente."},
    {"variable": "complete_basico", "definition": "Linha completa para o modelo básico (ROA, PL/ativo, log do ativo)", "unit": "booleano", "formula": "", "limitation": ""},
    {"variable": "complete_ampliado", "definition": "Linha completa para o modelo ampliado (básico + FCO/ativo, crescimento da receita, dívida/ativo)", "unit": "booleano", "formula": "", "limitation": "Amostra comum aos dois modelos."},
    {"variable": "complete_opcional", "definition": "Linha completa também para caixa/ativo e giro do ativo", "unit": "booleano", "formula": "", "limitation": ""},
    {"variable": "instrument_carried_from", "definition": "Referência da observação anterior de onde vieram instrumento e liquidez, quando a demonstração usada não os tinha", "unit": "data", "formula": "", "limitation": "Informação anterior à data de formação."},
    {"variable": "endpoints_observed", "definition": "Volume positivo no provedor nos dois extremos da janela", "unit": "booleano", "formula": "", "limitation": "Substitui a checagem de negócio na B3, cujos arquivos não estão mais no projeto."},
    {"variable": "net_income_total_ttm", "definition": "Lucro/prejuízo líquido total TTM canônico", "unit": "BRL nominal", "formula": "", "limitation": "Não é apenas lucro atribuível aos controladores; obrigatório, sem log ou winsorização"},
    {"variable": "equity_total", "definition": "Patrimônio líquido total na data reportada", "unit": "BRL nominal", "formula": "", "limitation": "Pode ser negativo."},
    {"variable": "financial_debt_identified", "definition": "Dívida financeira identificada de curto e longo prazo", "unit": "BRL nominal", "formula": "", "limitation": "Não é passivo total; zeros são valores reportados."},
    {"variable": "cash", "definition": "Caixa e equivalentes de caixa reportados", "unit": "BRL nominal", "formula": "", "limitation": ""},
    {"variable": "assets", "definition": "Ativo total na data reportada", "unit": "BRL nominal", "formula": "", "limitation": ""},
    {"variable": "assets_average", "definition": "Média do ativo atual e de doze meses antes", "unit": "BRL nominal", "formula": "(assets + assets_prior_year_at_current_cutoff) / 2", "limitation": ""},
    {"variable": "revenue_ttm_yoy", "definition": "Crescimento da receita TTM no corte (robustez)", "unit": "razão", "formula": "", "limitation": "Nulo quando a base contábil entre os TTM não é comprovada."}]
Path("examples/prepare_didactic_panel_v5_common_dates.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
print(len(features), [s[0] for s in c["sensitivity_scenarios"]], len(aliases))
