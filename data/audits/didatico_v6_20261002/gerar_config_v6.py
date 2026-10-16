"""Gerador de examples/prepare_didactic_panel_v6*.json (base didática v6).

Executar da raiz. Copiado em 03/10/2026 da pasta de rascunhos da sessão do Claude, antes da limpeza
limpeza_20261003, para preservar a proveniência da configuração versionada.
Gera a versão inicial. A configuração versionada recebeu depois três ajustes, registrados no git:
"return_status_3m" em export_columns, gretl_export.booleans_as_integers = true e horizon_alternatives = [3].
Executá-lo sobrescreve a configuração versionada; use `git diff` para conferir.
"""
import copy
import json
from pathlib import Path

v5 = json.loads(Path("examples/prepare_didactic_panel_v5_common_dates.json").read_text("utf8"))
c = copy.deepcopy(v5)
c["method_version"] = "didactic-panel-6-share-class-priority-yahoo-liquidity-benchmark"
c["output"] = "../data/exports/mestrado_didatico_v6_classe_on_20261002"
c["inputs"]["panel"] = "../data/audits/formacao_v6_20261002/resultado/painel_formacao.parquet"
c["inputs"]["returns"] = "../data/audits/formacao_v6_20261002/resultado/retornos_formacao.parquet"
c["inputs"]["previous_sample"] = "../data/exports/mestrado_didatico_v5_datas_comuns_20261002/base_principal.parquet"
c["benchmark"] = {"symbol": "^BVSP", "return_column": "benchmark_return", "require": False}
c["winsorization"]["columns"] = c["winsorization"]["columns"] + ["excess_return_pct"]
c["winsorization_alternatives"] = [{"label": "w25", "quantiles": [0.025, 0.975]}]
GROUPS = {
    "Commodities e insumos": ["Agricultura (Açúcar, Álcool e Cana)", "Extração Mineral", "Metalurgia e Siderurgia", "Papel e Celulose",
                              "Petroquímicos e Borracha", "Petróleo e Gás"],
    "Utilidades": ["Energia Elétrica", "Saneamento, Serv. Água e Gás"],
    "Consumo": ["Alimentos", "Bebidas e Fumo", "Brinquedos e Lazer", "Comércio (Atacado e Varejo)", "Farmacêutico e Higiene",
                "Gráficas e Editoras", "Hospedagem e Turismo", "Têxtil e Vestuário"],
    "Saúde e educação": ["Educação", "Serviços médicos"],
    "Construção e imobiliário": ["Construção Civil, Mat. Constr. e Decoração"],
    "Indústria e transporte": ["Embalagens", "Máquinas, Equipamentos, Veículos e Peças", "Serviços Transporte e Logística"],
    "Tecnologia e telecom": ["Comunicação e Informática", "Telecomunicações"],
}
HOLDINGS = {  # "Emp. Adm. Part. - X" grouped like X; the abbreviated names of the CVM register are spelled out here
    "Emp. Adm. Part. - Agricultura (Açúcar, Álcool e Cana)": "Commodities e insumos", "Emp. Adm. Part. - Alimentos": "Consumo",
    "Emp. Adm. Part. - Comunicação e Informática": "Tecnologia e telecom", "Emp. Adm. Part. - Comércio (Atacado e Varejo)": "Consumo",
    "Emp. Adm. Part. - Const. Civil, Mat. Const. e Decoração": "Construção e imobiliário", "Emp. Adm. Part. - Educação": "Saúde e educação",
    "Emp. Adm. Part. - Energia Elétrica": "Utilidades", "Emp. Adm. Part. - Extração Mineral": "Commodities e insumos",
    "Emp. Adm. Part. - Hospedagem e Turismo": "Consumo", "Emp. Adm. Part. - Metalurgia e Siderurgia": "Commodities e insumos",
    "Emp. Adm. Part. - Máqs., Equip., Veíc. e Peças": "Indústria e transporte", "Emp. Adm. Part. - Petróleo e Gás": "Commodities e insumos",
    "Emp. Adm. Part. - Saneamento, Serv. Água e Gás": "Utilidades", "Emp. Adm. Part. - Sem Setor Principal": "Holdings sem setor principal",
    "Emp. Adm. Part. - Serviços Transporte e Logística": "Indústria e transporte", "Emp. Adm. Part. - Telecomunicações": "Tecnologia e telecom",
    "Emp. Adm. Part. - Têxtil e Vestuário": "Consumo"}
mapping = {s: g for g, sectors in GROUPS.items() for s in sectors} | HOLDINGS
c["sector_groups"] = {"column": "macro_sector", "unmapped": "error", "mapping": mapping}
c["export_columns"] = [x for x in c["export_columns"] if x not in ("cotahist_occurrence_start", "cotahist_occurrence_end")] + [
    "share_class", "selection_reason", "predecessor_ticker", "candidate_count", "eligible_count", "best_other_class_ticker",
    "best_other_class_volume_ratio", "yahoo_first_bar", "v10d_ticker", "v10d_provider_symbol", "benchmark_entry_adjusted_3m", "benchmark_exit_adjusted_3m"]
aliases = {k: v for k, v in c["gretl_export"]["columns"].items() if k != "instrument_carried_from"}
aliases |= {"macro_sector": "macro_sector", "share_class": "share_class", "benchmark_return_pct": "ibov3m_pct", "excess_return_pct": "exc3m_pct",
            "excess_return_pct_winsor": "exc3m_w", "benchmark_available": "ibov_available",
            "return_future_pct_winsor_w25": "ret3m_w25", "roa_pct_winsor_w25": "roa_w25", "equity_assets_pct_winsor_w25": "eq_assets_w25",
            "cfo_assets_pct_winsor_w25": "cfo_assets_w25", "revenue_growth_pct_winsor_w25": "growth_w25", "debt_assets_pct_winsor_w25": "debt_assets_w25",
            "cash_assets_pct_winsor_w25": "cash_assets_w25", "asset_turnover_winsor_w25": "turnover_w25", "excess_return_pct_winsor_w25": "exc3m_w25"}
assert len(set(aliases.values())) == len(aliases)
c["gretl_export"]["columns"] = aliases
drop = {"instrument_carried_from", "endpoints_observed"}
c["dictionary"] = [d for d in v5["dictionary"] if d["variable"] not in drop] + [
    {"variable": "share_class", "definition": "Classe do papel usado: ON, PN (PNA, PNB...) ou UNT", "unit": "categoria", "formula": "",
     "limitation": "Regra: ON quando tem série no Yahoo e passa na liquidez; senão PN; Unit por último."},
    {"variable": "selection_reason", "definition": "Motivo da escolha do papel na data de formação", "unit": "categoria", "formula": "",
     "limitation": "on_selected, pn_fallback, unit_fallback; nas linhas excluídas: below_threshold, history_incomplete, no_yahoo_series, no_listed_candidate."},
    {"variable": "predecessor_ticker", "definition": "Tickers anteriores do mesmo papel (renomeações validadas), em ordem", "unit": "texto", "formula": "", "limitation": ""},
    {"variable": "best_other_class_volume_ratio", "definition": "Volume financeiro do papel elegível mais negociado de outra classe sobre o do papel escolhido", "unit": "razão", "formula": "", "limitation": "Só quando há outra classe elegível."},
    {"variable": "presence", "definition": "Fração dos pregões do ano anterior à formação com volume positivo no Yahoo", "unit": "fração", "formula": "pregões com volume > 0 / pregões do calendário", "limitation": "Volume do Yahoo é quantidade de papéis; ver volume_basis."},
    {"variable": "mean_daily_volume", "definition": "Volume financeiro médio diário no ano anterior à formação", "unit": "R$", "formula": "média de fechamento × volume do Yahoo", "limitation": "Não é o volume financeiro oficial da B3."},
    {"variable": "endpoints_observed", "definition": "Volume positivo no provedor nos dois extremos da janela", "unit": "booleano", "formula": "", "limitation": ""},
    {"variable": "benchmark_return_pct", "definition": "Retorno do Ibovespa (^BVSP) nas mesmas datas de entrada e saída", "unit": "pontos percentuais", "formula": "100 × (índice na saída / índice na entrada − 1)", "limitation": "Índice de retorno total do Yahoo; sem barra em 02/01/2012."},
    {"variable": "excess_return_pct", "definition": "Retorno em excesso ao Ibovespa", "unit": "pontos percentuais", "formula": "return_future_pct − benchmark_return_pct", "limitation": "Alternativa à dependente oficial (retorno bruto)."},
    {"variable": "macro_sector", "definition": "Macrossetor: agrupamento explícito do setor de atividade CVM", "unit": "categoria", "formula": "", "limitation": "Holdings de um setor entram no grupo do setor; mapeamento em config_used.json."}]
Path("examples/prepare_didactic_panel_v6_share_class.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
print("config v6:", len(mapping), "setores mapeados;", len(aliases), "aliases")
