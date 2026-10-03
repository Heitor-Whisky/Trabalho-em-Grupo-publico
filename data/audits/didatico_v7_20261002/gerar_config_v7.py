"""Gerador de examples/prepare_didactic_panel_v7*.json (base didática v7).

Executar da raiz. Copiado em 03/10/2026 da pasta de rascunhos da sessão do Claude, antes da limpeza
limpeza_20261003, para preservar a proveniência da configuração versionada.
Gera a versão inicial. A configuração versionada recebeu depois três ajustes, registrados no git:
"return_status_3m" em export_columns, gretl_export.booleans_as_integers = true e horizon_alternatives = [3].
Executá-lo sobrescreve a configuração versionada; use `git diff` para conferir.
"""
import copy
import json
from pathlib import Path

v6 = json.loads(Path("examples/prepare_didactic_panel_v6_share_class.json").read_text("utf8"))
c = copy.deepcopy(v6)
c["method_version"] = "didactic-panel-7-through-2026-06-volume-first-alternative"
c["output"] = "../data/exports/mestrado_didatico_v7_20261002"
c["inputs"]["panel"] = "../data/audits/formacao_v7_20261002/resultado/painel_formacao.parquet"
c["inputs"]["returns"] = "../data/audits/formacao_v7_20261002/resultado/retornos_formacao.parquet"
c["inputs"]["previous_sample"] = "../data/exports/mestrado_didatico_v6_classe_on_20261002/base_principal.parquet"
c["alternative_returns"] = [{"name": "return_volume_first_pct", "column": "alt_return_yahoo_adj"}]
c["winsorization"]["columns"] = c["winsorization"]["columns"] + ["return_volume_first_pct"]
c["export_columns"] = c["export_columns"] + ["alt_ticker", "alt_share_class", "alt_provider_symbol", "alt_differs", "alt_return_status_3m",
                                             "alt_entry_traded_3m", "alt_exit_traded_3m", "beyond_panel_reference_horizon"]
alt_unavailable = ["no_instrument", "window_not_complete_in_calendar", "adjusted_close_missing_at_endpoint", "observed_without_volume_at_endpoint"]
c["sensitivity_scenarios"] = c["sensitivity_scenarios"] + [
    ["sem_datas_alem_do_painel", {"exclusion_flags": [{"column": "beyond_panel_reference_horizon", "code": "beyond_panel_reference_horizon",
                                                        "explanation": "Data de formação cujo trimestre anterior não está no painel (informação contábil desatualizada)"}]}],
    ["papel_por_volume_disponivel", {"exclusion_flags": [{"column": "alt_return_status_3m", "values": alt_unavailable, "code": "volume_first_return_unavailable",
                                                           "explanation": "Retorno do papel mais negociado indisponível ou sem volume num extremo"}]}]]
aliases = dict(c["gretl_export"]["columns"])
aliases |= {"return_volume_first_pct": "ret3m_vol_pct", "return_volume_first_pct_winsor": "ret3m_vol_w", "return_volume_first_pct_winsor_w25": "ret3m_vol_w25",
            "alt_share_class": "vol_share_class", "alt_differs": "vol_differs", "beyond_panel_reference_horizon": "beyond_horizon"}
assert len(set(aliases.values())) == len(aliases)
c["gretl_export"]["columns"] = aliases
c["dictionary"] = v6["dictionary"] + [
    {"variable": "return_volume_first_pct", "definition": "Retorno de 3 meses do papel mais negociado da companhia entre os que passam na liquidez (sensibilidade à regra ON)",
     "unit": "pontos percentuais", "formula": "100 × (ajustado de saída / entrada − 1) do papel de maior volume financeiro",
     "limitation": "Mesmas linhas e datas da base; difere do retorno principal quando o papel mais negociado não é a ON (alt_differs)."},
    {"variable": "alt_differs", "definition": "O papel mais negociado é diferente do papel escolhido pela regra ON > PN > Unit", "unit": "booleano", "formula": "", "limitation": ""},
    {"variable": "beyond_panel_reference_horizon", "definition": "O trimestre encerrado antes da data de formação não está no painel contábil",
     "unit": "booleano", "formula": "", "limitation": "Em 30/06/2026 todas as companhias usam o DFP 2025, embora os ITR do 1º trimestre de 2026 já tivessem sido entregues; o painel ainda não tem 2026."}]
Path("examples/prepare_didactic_panel_v7.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
print("config v7:", len(aliases), "aliases;", [s[0] for s in c["sensitivity_scenarios"]])
