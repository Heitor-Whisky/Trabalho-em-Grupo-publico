"""Planilha didática da base v17 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).

Derivada do gerador da v16.2 por derivar_excel_v17.py. Entradas: data/exports/mestrado_didatico_v17_20261030, data/audits/estimacao_v17_20261030/v17 (o módulo marketdata/estimation: grade,
mesma_amostra e analises), data/audits/didatico_v17_20261030 (trava contra a v16.2, comparação de resultados, agrupamentos, níveis do FCO), data/audits/didatico_v15_4_20261028 (versão do
documento da observação) e as análises da v15.2 (poucas observações, revisões). Saída: BASE_ESTUDO_MESTRADO_v17.xlsx.
Data e contagens são calculadas: DELIVERY é o dia do manifesto da estimação, a última etapa que a planilha lê, e nenhuma contagem da v17 é literal.
Especificação principal (docs/pesquisa/ESPECIFICACAO_V17.md): amostra desde 2012, retorno de 3 meses winsorizado 1/99, variante base; nos modelos em painel o t agrupado por empresa e data
(Cameron, Gelbach e Miller) com p pela t de Student (G − 1); no Fama-MacBeth o t de Newey-West (1 defasagem) com p pela t (T − 1). O t por empresa fica como comparação.
Abas: Apresentação, Números-chave, Critérios, Dicionário, Base, Descritivas, Correlações, Cenários, Qualidade, Empresas, Hipóteses, Resultados e Limitações. A aba Hipóteses foi escrita aqui,
depois da derivação, e lê data/audits/estimacao_v17_20261030/leitura_familia_v17.csv.
Executar da raiz: python data/audits/didatico_v17_20261030/gerar_excel_estudo_v17.py
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from marketdata.estimation.core import student_p

ROOT = Path.cwd()
BASE = ROOT / "data/exports/mestrado_didatico_v17_20261030"
EST = ROOT / "data/audits/estimacao_v17_20261030/v17"  # saída do módulo: grade, mesma_amostra e analises
AUD = ROOT / "data/audits/didatico_v17_20261030"
AUD4 = ROOT / "data/audits/didatico_v15_4_20261028"  # versão do documento da observação (v15.4)
ANA = EST / "analises"  # tabela principal, magnitudes, bootstrap (MQO e efeitos fixos), Driscoll-Kraay e testes fora da amostra
AUD2 = ROOT / "data/audits/didatico_v15_2_20261026"  # análises da v15.2 (poucas observações, revisões)
OUT = ROOT / "BASE_ESTUDO_MESTRADO_v17.xlsx"
VERSION, PREVIOUS = "v17", "v16.2"
# o dia em que a estimação terminou, a última etapa que a planilha lê
DELIVERY = pd.Timestamp((EST / "manifest.json").stat().st_mtime, unit="s", tz="UTC").tz_convert("America/Sao_Paulo").strftime("%d/%m/%Y")
RUMO = "BR_CVM_023450"
# correção 5 da formação v16 (signal_previous_selection_predecessors): sucessora <- antecessora cujo papel entra nos betas
SUCCESSIONS = [("BR_CVM_023264", "BR_CVM_018112"), ("BR_CVM_023574", "BR_CVM_022438"), ("BR_CVM_018970", "BR_CVM_018350"),
               ("BR_CVM_017450", RUMO), ("BR_CVM_024929", "BR_CVM_017639"), ("BR_CVM_025640", "BR_CVM_018970"), ("BR_CVM_026441", "BR_CVM_023426"),
               ("BR_CVM_026620", "BR_CVM_002577"), ("BR_CVM_024252", "BR_CVM_023140")]

NAVY, MID, LIGHT, BAND, GRID, TEXT, MUTED = "1F3864", "2F5597", "D9E1F2", "F3F5F9", "BFC7D5", "222222", "595959"
FONT = "Calibri"
thin = Side(style="thin", color=GRID)
BORDER = Border(bottom=thin)
H_FILL, S_FILL, B_FILL = PatternFill("solid", fgColor=NAVY), PatternFill("solid", fgColor=LIGHT), PatternFill("solid", fgColor=BAND)

V12_MARKS = ["v12_escala", "v12_controladores", "v12_escopo_operando", "v12_tolerancia", "v12_rota_fiscal", "v12_cemig", "v12_camil",
             "v12_mills", "v12_datacao_e2", "ir_diferido_revertido", "ponta_sem_negocio_cotahist", "direito_no_preco_minimo_ate_1pp"]
# Columns of the Base sheet: (variable, label, number format)
BASE_COLUMNS = [
    ("firm_id", "ID da empresa (Gretl)", "0"), ("company_id", "Código interno", "@"), ("cvm_code", "Código CVM", "@"), ("name", "Empresa", "@"),
    ("ticker", "Ticker", "@"), ("share_class", "Classe", "@"), ("sector", "Setor (CVM)", "@"), ("macro_sector", "Macrossetor", "@"),
    ("formation_date", "Data de formação", "dd/mm/yyyy"), ("reference_date", "Referência contábil", "dd/mm/yyyy"),
    ("knowledge_date", "Divulgação na CVM", "dd/mm/yyyy"), ("split", "Período (construção/teste)", "@"),
    ("entry_date", "Entrada da janela", "dd/mm/yyyy"), ("exit_date", "Saída da janela", "dd/mm/yyyy"),
    ("return_known_date", "Retorno conhecido em", "dd/mm/yyyy"),
    ("return_future_pct", "Retorno 3 meses (%)", "0.00"), ("return_future_pct_winsor", "Retorno 3 meses wins. (%)", "0.00"),
    ("excess_return_pct_winsor", "Excesso s/ Ibovespa wins. (pp)", "0.00"), ("excess_rf_pct_winsor", "Excesso s/ CDI wins. (pp)", "0.00"),
    ("ret_capm_pct_winsor", "Retorno ajustado CAPM wins. (pp)", "0.00"), ("ret_ff3_pct_winsor", "Retorno ajustado FF3 wins. (pp)", "0.00"),
    ("roa_pct", "ROA (%)", "0.00"), ("roa_pct_winsor", "ROA wins. (%)", "0.00"), ("equity_assets_pct_winsor", "PL/Ativo wins. (%)", "0.00"),
    ("ln_assets", "ln(Ativo)", "0.000"), ("cfo_assets_pct_winsor", "FCO/Ativo wins. (%)", "0.00"),
    ("revenue_growth_pct_winsor", "Cresc. receita wins. (%)", "0.00"), ("debt_assets_pct_winsor", "Dívida/Ativo wins. (%)", "0.00"),
    ("cash_assets_pct_winsor", "Caixa/Ativo wins. (%)", "0.00"), ("asset_turnover_winsor", "Giro do ativo wins.", "0.000"),
    # v12: regressoras de mercado (conjunto mercado)
    ("ln_me", "ln(Valor de mercado)", "0.000"), ("ln_bm_winsor", "ln(B/M) wins.", "0.000"), ("bm_winsor", "Book-to-market wins.", "0.000"),
    ("bm_pl_total_winsor", "B/M com PL total wins.", "0.000"), ("mom_pct_winsor", "Momento 12-1 wins. (%)", "0.00"),
    ("beta_capm_winsor", "Beta CAPM wins.", "0.000"),
    ("complete_basico", "Completa: modelo básico", "@"), ("complete_ampliado", "Completa: modelo ampliado (amostra comum)", "@"),
    ("complete_mercado", "Completa: conjunto mercado", "@"),
    ("price_source", "Fonte do preço", "@"), ("janela_com_alerta", "Janela com alerta", "@"), ("quebra_comparabilidade", "Quebra de comparabilidade", "@"),
    ("individual_presumido", "Individual presumido", "@"), ("ttm_trimestres_aceitos", "TTM de trimestres aceitos", "@"),
    ("continuidade_sem_ponte", "Continuidade sem ponte", "@"), ("recovered_company", "Companhia recuperada (round14)", "@"),
    ("new_v11", "Companhia nova v11", "@"), ("new_v11_2", "Companhia nova v11.2 (Smiles)", "@"), ("new_v12", "Companhia nova v12", "@"),
    ("new_v16", "Companhia nova v16 (Rumo Logística)", "@"),
    ("janela_apos_cancelamento_registro", "Janela após o cancelamento do registro na CVM", "@"),
    ("company_rows_main", "Linhas da empresa na principal", "0"), ("company_rows_common", "Linhas da empresa na comum", "0"),
    # v11.4: marcas de qualidade (não excluem; cada uma tem o seu cenário) e o macrossetor do FCA vigente na data
    ("preco_abaixo_1", "Preço de entrada < R$ 1", "@"), ("volume_baixo", "Volume médio < R$ 100 mil", "@"),
    ("patrimonio_negativo", "Patrimônio líquido negativo", "@"), ("salto_ativo", "Salto do ativo sem evento", "@"),
    ("entrega_atrasada", "Entrega atrasada (> 180 dias)", "@"), ("receita_negativa", "Receita TTM negativa", "@"),
    ("primeira_versao_ausente", "Primeira versão ausente", "@"),
    ("macrossetor_fca_na_data", "Macrossetor do FCA na data", "@"), ("provento_repetido_estado", "Teste de provento repetido", "@"),
    # v12: marcas das correções contábeis e de retorno (não excluem; cada uma tem o seu cenário)
    ("v12_escala", "v12: correção de escala", "@"), ("v12_controladores", "v12: lucro dos controladores", "@"),
    ("v12_escopo_operando", "v12: escopo por operando", "@"), ("v12_tolerancia", "v12: tolerância de 0,5% na rota", "@"),
    ("v12_rota_fiscal", "v12: rota fiscal (exercício em março)", "@"), ("v12_cemig", "v12: Cemig 2020", "@"), ("v12_camil", "v12: Camil", "@"),
    ("v12_mills", "v12: Mills 2T11", "@"), ("v12_datacao_e2", "v12: redatação pelo recebimento (E2)", "@"),
    ("ir_diferido_revertido", "IR diferido revertido (Fictor)", "@"), ("ponta_sem_negocio_cotahist", "Ponta sem negócio na COTAHIST (E14)", "@"),
    ("direito_no_preco_minimo_ate_1pp", "Direito no preço mínimo (até 1 pp)", "@"),
    # v12.1: transição do IFRS 16 e maturação pela antecessora do D1 (não excluem; cada uma tem o seu cenário)
    ("transicao_ifrs16", "v12.1: transição do IFRS 16", "@"), ("maturity_via_predecessor", "v12.1: maturação pela antecessora (D1)", "@"),
    # v12.2: sinais de mercado ajustados pelas correções de eventos, capitalização posterior ao documento e histórico ex ante
    ("sinal_mercado_ajustado", "v12.2: sinal de mercado ajustado", "@"), ("capitalizacao_pos_documento", "v12.2: capitalização posterior ao documento", "@"),
    ("prior_eligible_formations", "Formações anteriores elegíveis na data (ex ante)", "0"),
    # v12.3: capitalização corrigida do FF3
    ("capitalizacao_direitos_economicos", "v12.3: ON pela razão de direitos econômicos", "@"), ("capitalizacao_corrigida", "v12.3: capitalização corrigida", "@"),
    ("capitalizacao_restrita", "v12.3: valor de mercado restrito", "@"), ("evento_societario_sem_alerta", "v12.3: evento societário sem alerta", "@"),
    # v12.4: preço bruto da COTAHIST, pontas comprovadas pela B3 e meses do antecessor no beta
    ("preco_bruto_abaixo_1", "v12.4: preço bruto abaixo de R$ 1", "@"), ("entry_traded_b3_3m", "v12.4: entrada comprovada pela B3", "@"),
    ("exit_traded_b3_3m", "v12.4: saída comprovada pela B3", "@"), ("beta_months_predecessor", "v12.4: meses do antecessor no beta", "0"),
    # v14: marcas da avaliação dos gaps (não excluem; cada uma tem o seu cenário)
    ("liquidez_flexivel", "v14: papel pelo nível flexível da liquidez", "@"), ("historico_menor_que_um_ano", "v14: menos de um ano de listagem", "@"),
    ("ativo_anterior_individual", "v14: ativo anterior no escopo individual", "@"), ("contexto_restrito_superado", "v14: rota antes bloqueada por linha restrita", "@"),
    # v14.1: valor de mercado pela unit (hipótese de preço igual por ação dentro da unit)
    ("capitalizacao_unit", "v14.1: valor de mercado pela unit", "@"), ("capitalizacao_unit_alupar", "v14.1: Alupar pela unit", "@"),
    # v15: quantidade de ações de documento da CVM fora do acervo do FF3 (Azul)
    ("capitalizacao_quantidade_documental", "v15: quantidade documental fora do FF3", "@"),
    # v17: marcas das correções (não excluem; cada uma tem o seu cenário)
    ("cfo_ponte_substituida", "v17: FCO pela ponte", "@"), ("cfo_ponte_na", "v17: FCO NA", "@"), ("ttm_rotas_divergentes", "v17: TTM com rotas divergentes", "@"),
    ("capitalizacao_v17_corrigida", "v17: valor de mercado corrigido", "@"), ("sucessao_v17", "v17: beta com meses da antecessora", "@"),
]
EXTRA_DEFINITIONS = {
    "firm_id": ("Identificador numérico da companhia usado como unidade do painel no Gretl", "", "inteiro"),
    "company_id": ("Código interno da companhia (BR_CVM_ + código CVM)", "", "texto"),
    "cvm_code": ("Código da companhia na CVM", "", "texto"), "name": ("Razão social no cadastro da CVM", "", "texto"),
    "ticker": ("Código de negociação escolhido na data (ON > PN > Unit, com liquidez)", "", "texto"),
    "share_class": ("Classe do papel escolhido", "", "texto"), "sector": ("Setor de atividade no cadastro da CVM (ou no FCA do período)", "", "texto"),
    "macro_sector": ("Agrupamento dos setores em macrossetores", "", "texto"),
    "formation_date": ("Data de formação da carteira: fim do trimestre civil (datas comuns a todas as empresas)", "", "data"),
    "reference_date": ("Data de referência da demonstração usada (a mais recente divulgada até a formação)", "", "data"),
    "knowledge_date": ("Data de recebimento da demonstração pela CVM (informação disponível ao mercado)", "", "data"),
    "split": ("Período: construction (formações até 2019) ou test (a partir de 2020)", "", "texto"),
    "entry_date": ("Primeiro pregão da janela de retorno (após a formação)", "", "data"),
    "exit_date": ("Último pregão da janela de 3 meses", "", "data"),
    "return_known_date": ("Data em que o retorno da janela fica conhecido; na estimação expansiva, a data t só usa linhas com esta data até t", "", "data"),
    "excess_rf_pct_winsor": ("Retorno de 3 meses menos o CDI do mesmo período, winsorizado por data", "retorno − CDI", "pontos percentuais"),
    "complete_basico": ("A linha tem todas as regressoras do modelo básico (ROA, PL/ativo, ln ativo)", "", "booleano"),
    "complete_ampliado": ("A linha tem todas as regressoras do modelo ampliado; define a amostra comum aos dois modelos", "", "booleano"),
    "price_source": ("Fonte do preço do retorno: Yahoo ajustado, série de retorno total da B3, reconstrução documental, OPA ou sucessão de código", "", "texto"),
    "janela_com_alerta": ("A janela tem alerta de fonte, provento ou situação especial (cenário sem_janelas_com_alerta)", "", "booleano"),
    "quebra_comparabilidade": ("Indicador com quebra de comparabilidade por evento societário (curadoria parcial; cenário sem_quebra_comparabilidade)", "", "booleano"),
    "individual_presumido": ("Alguma regressora usa o demonstrativo individual por ausência de consolidado (ausência de controladas presumida)", "", "booleano"),
    "ttm_trimestres_aceitos": ("O lucro TTM do ROA soma quatro trimestres aceitos de cortes ou versões diferentes", "", "booleano"),
    "continuidade_sem_ponte": ("O lucro TTM depende da hipótese de continuidade contábil entre documentos sem ponte (hipótese de toda série TTM)", "", "booleano"),
    "recovered_company": ("Companhia recuperada na round14 (em boa parte em recuperação judicial; sem mapeamento contábil curado)", "", "booleano"),
    "company_rows_main": ("Número de linhas da companhia na amostra principal (contagem ex post; só para cenários)", "", "inteiro"),
    "company_rows_common": ("Número de linhas da companhia na amostra comum (contagem ex post; só para cenários)", "", "inteiro"),
}
FLAGS = ["preco_abaixo_1", "volume_baixo", "patrimonio_negativo", "salto_ativo", "entrega_atrasada", "receita_negativa", "primeira_versao_ausente"]
CHECK_LABELS = {"chaves": "Chaves únicas", "datas": "Ordem das datas", "sobreposicao_estrita": "Janelas sem sobreposição estrita",
                "indicadores_recalculados": "Regressoras recalculadas pelos componentes", "limiares": "Presença, cobertura e idade nos limites",
                "valores_finitos": "Retorno e regressoras finitos", "contagens": "Resumo igual à base", "dicionario_gretl": "Dicionário do Gretl completo",
                "dicionario_base": "Dicionário da base completo", "escala_na_base": "Nenhuma linha com escala suspeita na base",
                "fontes_retorno": "Fontes do retorno", "chaves_painel": "Chaves únicas do painel", "escala_suspeita": "Escala suspeita no painel",
                "dicionario_painel": "Dicionário do painel"}
LABELS = {v: l for v, l, _ in BASE_COLUMNS}
FILTER_LABELS = {
    "outside_reference_period": "Referência fora do período", "invalid_signal_date": "Data do sinal inválida", "ambiguous_reference": "Referência ambígua",
    "fora_do_periodo_confiavel_da_companhia": "Fora do período confiável da companhia (identidade do emissor)",
    "repeated_investment_window": "Janela de investimento repetida", "another_signal_in_quarter": "Outro sinal no trimestre",
    "stale_statement": "Demonstração defasada", "invalid_liquidity_timing": "Sem papel com liquidez medível na data",
    "liquidity_unavailable_or_below_threshold": "Liquidez insuficiente (presença < 95%)", "return_suspended": "Retorno suspenso (evento sem ajuste confiável)",
    "instrument_or_return_unavailable": "Instrumento ou retorno indisponível", "invalid_prices_or_dates": "Preços ou datas inválidos",
    "endpoint_not_observed": "Sem negociação em um extremo da janela", "core_internal_gap_in_feature": "Lacuna interna em regressora",
    "missing_or_invalid_feature": "Regressora ausente ou inválida", "feature_not_known_at_signal": "Regressora não conhecida na formação",
    "mixed_scope_feature": "Regressora com escopos misturados", "invalid_denominator": "Denominador inválido",
    "inconsistent_feature_components": "Indicador inconsistente com componentes", "insufficient_prior_history": "Maturação: menos de 4 observações anteriores",
}
SCENARIOS = {
    "main": "Amostra principal (referência de todos os cenários)",
    "crescimento_ttm_no_corte": "Crescimento da receita pelo TTM no corte, em vez do acumulado do ano contra o mesmo período do ano anterior",
    "com_maturacao_4": "Com a regra de maturação da v13 (4 formações anteriores elegíveis); a principal da v14 não a exige",
    "com_maturacao_4_sem_antecessora": "Com a maturação da v13, sem contar as formações da antecessora do D1",
    "liquidez_v13": "Regra de liquidez da v13 (presença de 95% e um ano): sem as linhas do nível flexível",
    "sem_historico_curto": "Sem os papéis com menos de um ano de listagem (entram pelo nível flexível de 6 meses)",
    "sem_ativo_anterior_individual": "Sem o ativo médio com o saldo individual do ano anterior (hipótese da v14)",
    "sem_contexto_restrito_superado": "Sem as rotas antes bloqueadas por linha restrita do mesmo período (hipótese da v14)",
    "sem_capitalizacao_unit": "Sem as linhas com valor de mercado pela unit (Santos Brasil, Taesa, Alupar, Somos; v14.1)",
    "sem_capitalizacao_unit_alupar": "Sem as linhas da Alupar com valor de mercado pela unit (convenção ~10% abaixo do valor das classes)",
    "sem_capitalizacao_quantidade_documental": "Sem as linhas com valor de mercado por quantidade de documento da CVM fora do FF3 (Azul 2018-03 e 2026-03; v15)",
    "sem_formacoes_2011": "Sem as formações de 2011 (cobertura inicial reduzida)",
    "minimo_8_obs": "Mínimo de 8 observações por companhia na principal (ex post, descritivo)",
    "minimo_8_obs_comum": "Mínimo de 8 observações por companhia na amostra comum (ex post, descritivo)",
    "ampliado_obrigatorio": "Crescimento da receita do mesmo documento e exigência das regressoras do ampliado",
    "sem_exigencia_negociacao_nos_extremos": "Sem exigir negociação observada nos dois extremos da janela",
    "idade_maxima_120_dias": "Demonstração com no máximo 120 dias na formação (principal: 200)",
    "referencias_2012_2024": "Só referências contábeis de 2012 a 2024",
    "papel_por_volume_disponivel": "Exige o retorno do papel mais negociado disponível",
    "sem_retornos_b3": "Sem retornos da série de retorno total da B3 (papéis sem série no Yahoo)",
    "com_continuidade_economica_smiles": "Inclui a janela da Smiles S.A. de 30/06/2017, assumindo continuidade econômica na incorporação (v11.3)",
    "regra_completa_cotahist": "Aplica a regra completa do E14 às pontas da janela sem negócio na COTAHIST (marca ponta_sem_negocio_cotahist; v12)",
    "maturacao_v8": "Regra de maturação da v8",
    "sem_janelas_com_alerta": "Sem janelas com alerta de fonte, provento ou situação especial",
    "crescimento_sem_base_pequena": "Sem crescimento da receita sobre base pequena do ano anterior",
    "sem_recuperadas": "Sem as companhias recuperadas na round14",
    "sem_quebra_comparabilidade": "Sem indicadores com quebra de comparabilidade por evento societário",
    "sem_novas_v11": "Sem as companhias novas da v11",
    "sem_novas_v11_2": "Sem a Smiles S.A. original (nova na v11.2)",
    "sem_novas_v12": "Sem as companhias novas da v12 (universo sem o requisito ex post de cinco anos e antecessoras do D1; v12)",
    "sem_gol_20250630": "Sem a janela da GOL de 30/06/2025 (reorganização)",
    "sem_subscricoes_incertas": "Sem subscrições reconstruídas em que um tique do direito pesa mais de 1 pp",
    "sem_individual_presumido": "Sem linhas com individual por ausência presumida de controladas",
    "sem_ttm_trimestres_aceitos": "Sem linhas com lucro TTM de trimestres aceitos de cortes diferentes",
    "sem_continuidade_sem_ponte": "Sem a hipótese de continuidade contábil entre documentos sem ponte (só sensibilidade)",
    "minimo_20_obs": "Só companhias com ao menos 20 linhas na principal (contagem ex post)",
    "minimo_20_obs_comum": "Amostra comum, contando 20 linhas dentro da própria comum",
    "minimo_16_obs": "Só companhias com ao menos 16 linhas na principal (contagem ex post)",
    "minimo_16_obs_comum": "Amostra comum, contando 16 linhas dentro da própria comum",
    "demonstracao_anterior_R1": "Usa a demonstração anterior quando falta a do trimestre (regra R1)",
    "demonstracao_anterior_R2": "Usa a demonstração anterior quando falta a do trimestre (regra R2)",
    "sem_preco_abaixo_1": "Sem papéis de centavos: fechamento bruto de entrada abaixo de R$ 1 (v11.4)",
    "sem_volume_baixo": "Sem papéis com volume médio diário abaixo de R$ 100 mil (v11.4)",
    "sem_patrimonio_negativo": "Sem companhias com patrimônio líquido negativo (v11.4)",
    "sem_salto_ativo": "Sem saltos do ativo acima de 3 vezes sem evento societário documentado (v11.4)",
    "sem_entrega_atrasada": "Sem demonstrações novas com mais de 180 dias entre a referência e a formação (v11.4)",
    "sem_receita_negativa": "Sem receita dos últimos 12 meses negativa (v11.4)",
    "sem_primeira_versao_ausente": "Sem linhas cuja primeira versão do documento não está nos dados abertos (v11.4)",
    "deslistagem_menos_30": "Acrescenta as janelas do fim da negociação sem retorno observado, com retorno de -30% (v11.4)",
    "deslistagem_menos_100": "Acrescenta as mesmas janelas com retorno de -100% (perda total; v11.4)",
    "e10_limite_inferior": "Acrescenta as subscrições suspensas do E10 com os direitos sem valor (limite inferior; v11.4)",
    "e10_limite_superior": "Acrescenta as mesmas subscrições com os direitos pelo preço observado ou a um tique (limite superior; v11.4)",
    "sem_maturacao_antecessora": "Sem contar as formações da antecessora do D1 na maturação da sucessora (Ambev, IMC e AES Tietê; v12.1)",
    "bm_com_pl_negativo": "B/M também com patrimônio <= 0, como na v12.2 (a principal da v12.3 deixa o B/M nulo; só o conjunto mercado muda)",
    "bm_pl_total": "B/M com o patrimônio líquido total no numerador, a regra até a v16.2 (só o conjunto mercado muda; colunas bm_pl_total e complete_mercado_anterior na base)",
    "bm_nivel_dois_tamanhos": "Conjunto mercado com B/M em nível e os dois tamanhos (ln do ativo e ln do valor de mercado), a especificação até a v16.2",
}
LOCK_CAUSES = {
    "rumo_d1": "Rumo pela identidade do emissor (ALLL3 próprio; RAIL3 desde o próprio ISIN)",
    "maturacao_antecessora": "Maturação com as formações da antecessora do D1", "linhagem_somos": "Somos: sucessão de liquidez ABRE11 > SEDU3",
    "linhagem_sinqia": "Sinqia: sucessão de liquidez SNSL3M > SQIA3", "contax_tipo": "Contax 31/12/2019: correção de sucessão com direitos",
    "capitalizacao_v12_3": "Valor de mercado corrigido ou restrito (capitalização da v12.3)", "bm_pl_nao_positivo_ou_capitalizacao": "B/M nulo com patrimônio <= 0 ou capitalização corrigida",
    "limites_bm_por_data": "Cópias winsorizadas do B/M (limites de cada data com a população nova)", "conjunto_mercado": "Conjunto mercado (B/M nulo ou capitalização restrita)",
    "setor_por_predominancia": "Setor por predominância de segmento (emissores sem setor principal)", "insumo_formacao_v12_3": "Identificação do arquivo da formação v12.3 (retorno igual)",
    "sinais_mercado_v12_2": "Sinais de mercado com as correções de eventos (momento, betas, retornos ajustados)",
    "sinais_de_mercado_v13": "Sinais de mercado: barras mensais comprovadas pela B3 e betas das companhias com painel novo",
    "limites_de_winsorizacao_por_data": "Cópias winsorizadas (limites de cada data com valores e conjuntos novos)",
    "conjuntos_e_contagens": "Conjuntos (complete_*) e contagens por companhia", "painel_contabil_v13": "Mudança documentada no painel contábil v13",
    "controles_v9": "Controles v9 (BrasilAgro, Fleury, Vittia: evidência documental e código vigente)", "waiver": "Operando reapresentado aceito (waiver)",
    "controles_v9+controles_v9+waiver": "Controles v9 e waiver (BrasilAgro)", "metadados_v5": "Datas de janela corrigidas (Camil, Jalles)",
    "invariancia_dfc": "Totais do DFC comparáveis entre métodos (Allpark, Auren)",
    "insumo_formacao_v12_2": "Identificação do arquivo da formação v12.2 (retorno igual)", "capitalizacao_copel": "Capitalização da Copel 31/03/2026 corrigida",
    "insumo_v12_1": "Identificação do arquivo de séries B3 (retorno igual)", "curadoria_cur09": "Alerta de comparabilidade do CUR09 (OGPar 1T14)",
    "companhia_nova": "Companhia nova da v12 (new_v12)", "correcao_v12": "Correção de retorno da v12",
    "painel_v12": "Mudança documentada no painel contábil v12", "maturacao": "Maturação refeita por mudança de outra linha da companhia",
    "d1": "Decisão D1 (identidade do emissor)", "winsorizacao": "Cópias winsorizadas (limites por data mudam com a população)",
    "insumo_v12": "Identificação dos arquivos de preço (retorno igual)", "contagem_da_companhia": "Contagens de linhas da companhia (company_rows_*)",
    "teste_provento_v12": "Teste de provento das janelas que a v11.4 não testara", "outra": "Sem causa classificada",
    # v14
    "maturacao": "Maturação fora da base principal (a regra da v13 é o cenário com_maturacao_4)",
    "formacao:liquidez_v14": "Liquidez pelo nível flexível (presença de pelo menos 90% e pelo menos 182 dias de listagem)",
    "painel_contabil_v14_1": "Mudança documentada no painel contábil v14.1 (documento posterior da mesma referência)",
    "proveniencia_formacao_v14_1": "Identificação dos arquivos da formação v14.1 (retorno igual)",
    # v15 (trava como relatório de mudanças)
    "proveniencia_formacao_v15_1": "Identificação dos arquivos da formação v15.1",
    "painel_contabil_v15_1": "Mudança no painel contábil v15.1 (versões do RAD que saem), só nas companhias documentadas no release-panel",
    "formacao_ou_painel_v15_1": "Formação v15.1 (corte estrito dos sinais de mercado) ou painel contábil v15.1",
    "formacao:candidato_corrigido": "Candidato corrigido (censura de 2011 ou fim de cobertura de 2026)",
    "formacao:jsl_serie_b3": "JSL 2011-2020 pela série B3 (sem cobertura do Yahoo)",
    "painel:escopo_ano_anterior": "Ativo médio com o saldo individual do ano anterior (hipótese)",
    "formacao:liquidez_v14+painel:escopo_ano_anterior": "Liquidez pelo nível flexível e ativo anterior individual",
    "painel_contabil_ou_formacao_v14": "Mudança documentada no painel contábil v14 ou na formação v14",
    "proveniencia_formacao_v14": "Identificação dos arquivos da formação v14 (retorno igual)", "sinais_de_mercado": "Sinais de mercado das linhas alteradas",
}
DEPS = [("retorno", "Retorno"), ("excesso_ibov", "Excesso s/ Ibovespa"), ("capm", "Ajustado CAPM"), ("ff3", "Ajustado FF3")]
SETS = [("basico", "básico"), ("ampliado", "ampliado"), ("mercado", "mercado")]


def br(x, d=0):
    """Número no padrão brasileiro (milhar com ponto, decimal com vírgula)."""
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def dbr(t):
    return pd.Timestamp(t).strftime("%d/%m/%Y")


def style_header(ws, row, ncols, fill=H_FILL, color="FFFFFF", bold=True, height=30):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill, cell.font = fill, Font(name=FONT, bold=bold, color=color, size=10)
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[row].height = height


def title(ws, text, subtitle=None):
    ws.sheet_view.showGridLines = False
    ws["A1"] = text
    ws["A1"].font = Font(name=FONT, size=16, bold=True, color=NAVY)
    ws.row_dimensions[1].height = 26
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(name=FONT, size=10, italic=True, color=MUTED)
    return 4


def write_table(ws, df, start_row, formats=None, widths=None, band=True, wrap_cols=(), set_widths=True):
    formats = formats or {}
    for j, c in enumerate(df.columns, 1):
        ws.cell(row=start_row, column=j, value=c)
    style_header(ws, start_row, len(df.columns))
    for i, row in enumerate(df.itertuples(index=False), start_row + 1):
        for j, v in enumerate(row, 1):
            if v is not None and not isinstance(v, str) and pd.isna(v):
                v = None
            elif isinstance(v, pd.Timestamp):
                v = v.to_pydatetime()
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = Font(name=FONT, size=10, color=TEXT)
            cell.border = BORDER
            col = df.columns[j - 1]
            if col in formats:
                cell.number_format = formats[col]
            cell.alignment = Alignment(wrap_text=col in wrap_cols, vertical="top")
            if band and (i - start_row) % 2 == 0:
                cell.fill = B_FILL
    if set_widths:
        for j, c in enumerate(df.columns, 1):
            ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(c, max(10, min(45, len(str(c)) + 4)))
    return start_row + len(df) + 2


def section(ws, row, text):
    ws.cell(row=row, column=1, value=text).font = Font(name=FONT, size=12, bold=True, color=MID)
    return row + 1


def para(ws, row, text, ncols=8, height=None):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    cell = ws.cell(row=row, column=1, value=text)
    cell.font = Font(name=FONT, size=10, color=TEXT)
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[row].height = height or max(15, 15 * (len(text) // 120 + 1))
    return row + 1


def student_critical(df, p=0.05):
    """Two-sided critical value of Student's t, by bisection on the p-value of the estimation module (the environment has no scipy)."""
    low, high = 1.0, 10.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if student_p(mid, df) > p else (low, mid)
    return (low + high) / 2


def main():
    b = pd.read_parquet(BASE / "base_principal.parquet")
    summary = json.loads((BASE / "summary.json").read_text("utf8"))
    config = json.loads((BASE / "config_used.json").read_text("utf8"))
    dictionary = pd.read_parquet(BASE / "dicionario.parquet")
    sens = pd.read_csv(BASE / "sensibilidade.csv")
    filters = pd.read_csv(BASE / "filtros_perdas.csv")
    desc = pd.read_csv(BASE / "descritivas.csv")
    corr = pd.read_csv(BASE / "correlacoes.csv")
    vif = pd.read_csv(BASE / "colinearidade.csv")
    macro = pd.read_csv(BASE / "composicao_macrossetor.csv")
    sector = pd.read_csv(BASE / "composicao_setorial.csv")
    firms = pd.read_csv(BASE / "por_empresa.csv")
    universe = pd.read_csv(BASE / "universo_amostra.csv")
    state = pd.read_parquet(BASE / "estado_empresa_data.parquet")
    gate = json.loads((BASE / "qualidade/qualidade.json").read_text("utf8"))
    extra = pd.read_csv(BASE / "cenarios_linhas_adicionais.csv")
    main_grid = lambda t: t[(t.winsorizacao == "1_99") & (t.variante == "base")].drop(columns=["winsorizacao", "variante"])  # v12.3: grade principal
    inside = main_grid(pd.read_csv(EST / "grade/dentro_da_amostra.csv"))
    outside = main_grid(pd.read_csv(EST / "grade/fora_da_amostra.csv"))
    same = pd.read_csv(EST / "mesma_amostra/comparacao_mesma_amostra.csv")
    raw2 = json.loads((AUD / "trava_v17.json").read_text("utf8"))
    lock_cells = pd.read_csv(AUD / "celulas_alteradas_v17.csv")
    levels = pd.read_csv(AUD / "niveis_fco_v17.csv")
    few = json.loads((AUD2 / "companhias_poucas_observacoes_v15_2.json").read_text("utf8"))
    known = json.loads((AUD2 / "revisoes_conhecidas_v15_2.json").read_text("utf8"))
    cmp16 = json.loads((AUD / "comparacao_resultados_v17_v16_2.json").read_text("utf8"))
    oos_v15_3, clu = cmp16["resumo_fora_da_amostra_v16"], cmp16["agrupamento_v16"]
    decomp = cmp16["completa_v17_contra_completa_v16_2"]
    tclu = pd.read_csv(AUD / "t_agrupamentos_principais_v17.csv")
    obsdoc = json.loads((AUD4 / "documento_observacao_versao_anterior_v15_4.json").read_text("utf8"))
    principal = pd.read_csv(ANA / "tabela_principal.csv")
    magnitudes = pd.read_csv(ANA / "magnitudes.csv")
    boot = pd.read_csv(ANA / "bootstrap_selvagem.csv")
    dk = pd.read_csv(ANA / "driscoll_kraay.csv")
    oos_tests = pd.read_csv(ANA / "fora_da_amostra_testes.csv")
    vif_periodo = pd.read_csv(ANA / "vif_por_periodo.csv")
    for t in (inside,):  # v15.5: t principal (duplo no painel, Newey-West no Fama-MacBeth) e p pela t de Student
        fm = t.modelo.eq("fama_macbeth")
        t["t_principal"] = np.where(fm, t.t, t.t_duplo)
        t["p_principal"] = np.where(fm, t.p_t, t.p_duplo_t)
    raw = json.loads((ROOT / "data/audits/didatico_v12_1_20261017/trava_v12_1.json").read_text("utf8"))
    # adaptador: a trava da v12.1 no formato que o resto do gerador lê (linhas_v11_4 = linhas da versão anterior, aqui a v12)
    # adaptador: a trava v12.1 -> v12.2 (mesmas linhas) no formato que o resto do gerador lê (linhas_v11_4 = versão anterior, aqui a v12.1)
    # v13: a trava v12.4 -> v13 no formato que o resto do gerador lê (linhas_v11_4 = versão anterior, aqui a v12.4)
    # v14: a trava v13 -> v14 no mesmo formato (linhas_v11_4 = versão anterior, aqui a v13)
    # v14.1: a trava v14 -> v14.1 no mesmo formato (linhas_v11_4 = versão anterior, aqui a v14)
    # v15: a trava v14.1 -> v15 é relatório de mudanças; causa da linha nova = primeira exclusão na v14.1 (v14_1:<etapa>), da que sai =
    # primeira exclusão na v15 (v15:<etapa>); "outra" = linhas sem estado na outra entrega (linhas_sem_causa)
    step = lambda k: (lambda s: FILTER_LABELS.get(s, s))(k.split(":", 1)[-1])
    # v16: a trava v15.5 -> v16 (trava_v16.py) confere que cada linha nova é da Rumo Logística ou de companhia com demonstração alterada e
    # que cada célula alterada nas linhas comuns tem causa (celulas_alteradas_v16.csv); a trava falha antes desta planilha se alguma não tiver
    t2 = raw2["base_principal.parquet"]
    by_cause = lock_cells.groupby("causa").size().to_dict() if len(lock_cells) else {}
    lock = {"linhas_v11_4": t2["linhas"]["v16_2"], "linhas_v12": t2["linhas"]["v17"], "companhias_v11_4": t2["companhias"]["v16_2"],
            "companhias_v12": t2["companhias"]["v17"], "linhas_novas": {k: v for k, v in t2["linhas_novas"].items() if v},
            "linhas_retiradas": t2["linhas_retiradas"], "linhas_novas_fora_das_companhias_novas": [],
            "colunas_com_outra": sorted(t2["fora_das_causas"]), "celulas_alteradas_por_causa": {**by_cause, "outra": int(by_cause.get("outra", 0))}}
    LOCK_CAUSES.update({"pit_v17": "Célula alterada no painel contábil v17 (comparador da rodada)",
                        "valor_documentado": "FCO substituído pela ponte em base única (nível 1)", "valor_na": "Valor tornado NA por evidência (nível 2 do FCO, giro e correções da v16)",
                        "formacao_capitalizacao": "Valor de mercado corrigido por documento (77 formações da curadoria)",
                        "formacao_sucessao": "Sucessoras da v17: sinais e liquidez com a antecessora", "formacao_retorno": "Correções e suspensões de retorno da v17",
                        "formacao_regra": "Regras da v17 na formação (fator de janela única, datas de evento estritas, fechamento do índice)",
                        "formacao_contabil": "Demonstração alterada, lida na formação", "formacao_demonstracao": "A formação passou a usar outra demonstração da companhia",
                        "formacao_retornos": "Tabela de retornos da formação (proveniência do arquivo de correções)", "linhagem_v17": "Linhagem contábil alterada",
                        "escopo_b3": "Catálogo da regra B3", "marcas_v17": "Marcas por linha", "alertas_v17": "Alertas de comparabilidade novos",
                        "pl_controladores": "B/M com o PL dos controladores no numerador", "crescimento_periodo": "Período do crescimento revisto (D10)",
                        "limites_recalculados": "Cópias winsorizadas recalculadas pelos limites da base", "historico_recalculado": "Contagens por companhia recalculadas",
                        "rumo": "Rumo Logística (BR_CVM_023450), nova na v16",
                        "com_causa": "Linha nova com célula aceita na trava da formação",
                        "selecao_previa": "Betas e sinais das sucessoras com os meses do papel da antecessora (correção 5 da formação v16)",
                        "limites_por_data": "Cópias winsorizadas (limites de cada data com a Rumo Logística e os valores alterados)",
                        "historico_da_companhia": "Contagens e histórico ex ante das companhias com linhas novas, retiradas ou alteradas",
                        "renumeracao": "Identificadores numéricos (estimation_id, firm_id) renumerados pela linha nova",
                        "outra": "Outra (sem causa classificada)"})
    marks_summary = json.loads((ROOT / "data/audits/didatico_v12_1_20261017/resumo_marcas_v12_1.json").read_text("utf8"))
    missing = [v for v, _, _ in BASE_COLUMNS if v not in b.columns]
    if missing:
        raise ValueError(f"colunas ausentes na base: {missing}")

    # scenario descriptions from the configuration (flag scenarios, company flags and fixed extra rows of the v12)
    scen_of_flag = {}
    for name, column, explanation in config["scenario_flags"]:
        scen_of_flag[column] = name
        SCENARIOS.setdefault(name, explanation + (" (v12)" if column in V12_MARKS else ""))
    for f in config["company_flags"]:
        scen_of_flag[f["column"]] = f["scenario"]
        SCENARIOS.setdefault(f["scenario"], "Sem as linhas da marca " + f["column"] + ": " + f["explanation"][0].lower() + f["explanation"][1:])
    scen_of_flag["ponta_sem_negocio_cotahist"] = "regra_completa_cotahist"
    fixed = {r["label"]: r for r in config["extra_row_scenarios"].get("fixed_rows", [])}
    for label, r in fixed.items():
        who = extra.loc[extra.scenario == label, ["name", "formation_date"]].iloc[0]
        SCENARIOS.setdefault(label, f"Acrescenta a janela da {who['name']} de {dbr(who['formation_date'])}. {r['note']} (v12)")
    for r in config["extra_row_scenarios"].get("replaced_rows", []):
        SCENARIOS.setdefault(r["label"], r["note"])
    undescribed = sorted(set(sens.scenario) - set(SCENARIOS))
    if undescribed:
        raise ValueError(f"cenários sem descrição: {undescribed}")

    names_of = universe.set_index("company_id")["name"].to_dict()
    dmap = dictionary.set_index("variable")
    # desde a v15.5 o texto é "(fim do NEFIN no arquivo usado)"; o padrão antigo, com o parêntese fechando logo, não casava mais
    nefin = re.search(r"(\d{2}/\d{2}/\d{4}) \(fim do NEFIN", str(dmap.loc["ret_capm_pct", "limitation"]))
    nefin_end = nefin.group(1) if nefin else None
    if not nefin_end:
        raise ValueError("fim do NEFIN não encontrado no dicionário (ret_capm_pct)")
    nefin_ts = pd.to_datetime(nefin_end, dayfirst=True) if nefin_end else None
    no_adjusted = b.ret_capm_pct.isna()
    no_adjusted_after = int((no_adjusted & (b.exit_date > nefin_ts)).sum()) if nefin_ts is not None else None
    no_adjusted_dates = sorted(pd.to_datetime(b.loc[no_adjusted & (b.exit_date > nefin_ts), "formation_date"]).dt.date.unique()) if nefin_ts is not None else []

    wb = Workbook()
    n, firms_n = len(b), b.company_id.nunique()
    common = b[b.complete_ampliado]
    market = b[b.complete_mercado]
    dates_n = b.formation_date.nunique()
    first_date, last_date = dbr(b.formation_date.min()), dbr(b.formation_date.max())
    new_universe = universe[universe.new_v12]
    new_rows = b[b.new_v12]
    rumo_rows = b[b.new_v16]
    rumo_name = names_of.get(RUMO, "Rumo Logística")
    short_series = int((firms.observations < 20).sum())
    lock_new = lock["linhas_novas"]
    lock_out = range(lock["linhas_retiradas"])  # a trava v16 conta as linhas que saem (todas de companhias com demonstração alterada)
    lock_in_other = pd.DataFrame(lock["linhas_novas_fora_das_companhias_novas"])
    unexplained = len(lock["colunas_com_outra"]) + int(lock["celulas_alteradas_por_causa"].get("outra", 0))
    contax = state.iloc[0:0]  # v12.1: a Contax 31/12/2019 está na base (contax_tipo), descrita na trava
    contax_excl = FILTER_LABELS.get(contax.primary_exclusion.iloc[0], contax.primary_exclusion.iloc[0]).lower() if len(contax) else None
    contax_why = str(filters.set_index("step").explanation.get(contax.primary_exclusion.iloc[0], "")) if len(contax) else ""
    elet = pd.DataFrame({"company_id": ["BR_CVM_014176"], "formation_date": ["2018-06-30"]})  # Eletropaulo 30/06/2018, na base desde a v12
    elet = elet[[((b.company_id == c) & (pd.to_datetime(b.formation_date).dt.tz_localize(None) == pd.Timestamp(d))).any() for c, d in zip(elet.company_id, elet.formation_date)]]

    fco_sub, fco_na, cap_rows, succ_rows, ttm_rows = (int(b[c].sum()) for c in ("cfo_ponte_substituida", "cfo_ponte_na", "capitalizacao_v17_corrigida", "sucessao_v17", "ttm_rotas_divergentes"))
    level_n = levels.nivel.value_counts().to_dict()
    pairs_n = len(config["maturity_predecessors"])
    dates_main = b.loc[~b.formacao_2011, "formation_date"].nunique()
    critical = student_critical(dates_main - 1)
    low_2011 = b[b.formacao_2011].sort_values("equity_assets_pct").iloc[0]
    amp = b[b.complete_ampliado]
    corr_all = float(amp.equity_assets_pct_winsor.corr(amp.debt_assets_pct_winsor))
    corr_2012 = float(amp[~amp.formacao_2011].equity_assets_pct_winsor.corr(amp[~amp.formacao_2011].debt_assets_pct_winsor))

    # 1. Apresentação
    ws = wb.active
    ws.title = "Apresentação"
    r = title(ws, "Base do estudo: fundamentos financeiros e retornos futuros trimestrais",
              f"Base didática {VERSION} · {DELIVERY} · a {PREVIOUS} com as correções da revisão geral: painel contábil, valor de mercado, sucessões, retornos e FCO; B/M pelo PL dos controladores, "
              "ln(B/M) e um só tamanho no conjunto mercado; desde 2012, t agrupado por empresa e data · amostra principal do estudo")
    r = section(ws, r, "O que é")
    r = para(ws, r, f"Painel de companhias abertas não financeiras brasileiras em {dates_n} datas trimestrais ({first_date[3:]} a {last_date[3:]}). Cada linha é uma "
                    "empresa numa data de formação: os indicadores contábeis conhecidos naquela data (ROA, PL/ativo, tamanho, FCO/ativo, crescimento da "
                    "receita, dívida/ativo), os sinais de mercado da data (valor de mercado, book-to-market, momento e beta) e o retorno da ação nos três "
                    "meses seguintes, bruto, em excesso ao Ibovespa e ajustado por CAPM e Fama-French 3. A pergunta do estudo é se os fundamentos ajudam a "
                    "explicar ou prever esses retornos.", ncols=2, height=62)
    r = para(ws, r, "Nenhuma informação futura entra nos indicadores: só demonstrações recebidas pela CVM até a formação. O retorno começa no primeiro pregão "
                    "depois da formação. Na v12 o universo deixa de exigir, ex post, cinco anos de DFP e ITR.", ncols=2, height=32)
    r += 1
    r = section(ws, r, "Números principais")
    key = pd.DataFrame([
        ("Observações (empresa × data) na amostra principal", n), ("Empresas na amostra principal", firms_n),
        ("Observações na amostra comum (modelos básico e ampliado)", len(common)), ("Empresas na amostra comum", common.company_id.nunique()),
        ("Observações completas no conjunto mercado", len(market)), ("Empresas no conjunto mercado", market.company_id.nunique()),
        ("Observações com retorno ajustado por CAPM e FF3", int(b.ret_capm_pct_winsor.notna().sum())),
        ("Datas de formação", dates_n), ("Observações de construção (até 2019)", int((b.split == "construction").sum())),
        ("Observações de teste (2020 em diante)", int((b.split == "test").sum())),
        ("Companhias novas da v12 no universo (new_v12)", len(new_universe)), ("Companhias novas da v12 com linhas na base", new_rows.company_id.nunique()),
        ("Linhas das companhias novas da v12", len(new_rows)),
        (f"Linhas da {rumo_name} (nova na v16, new_v16)", len(rumo_rows)),
        (f"Linhas na {PREVIOUS} → {VERSION}", f"{br(lock['linhas_v11_4'])} → {br(lock['linhas_v12'])}"),
    ], columns=["Indicador", "Valor"])
    r = write_table(ws, key, r, formats={"Valor": "#,##0"}, widths={"Indicador": 58, "Valor": 14})
    r = section(ws, r, "Abas desta planilha")
    guide = pd.DataFrame([
        ("Números-chave", "Contagens por ano, período, macrossetor e setor"), ("Critérios", "Regras de inclusão e o funil de exclusões, etapa por etapa"),
        ("Dicionário", "Definição, fórmula, unidade e limitação de cada coluna da aba Base; nome no Gretl"),
        ("Base", "As observações da amostra principal com as colunas do estudo (filtros ativados)"),
        ("Descritivas", "Estatísticas das variáveis winsorizadas e fatores de inflação da variância"), ("Correlações", "Correlações entre as variáveis do estudo"),
        ("Cenários", "Sensibilidades: o que muda em cada uma e quantas observações restam"),
        ("Qualidade", "Portão de qualidade, marcas por linha (v11.4 a v17), cenários com linhas adicionais e trava contra a v16.2"),
        ("Empresas", "Cobertura de cada empresa na amostra"),
        ("Resultados", "Coeficientes dentro da amostra (básico, ampliado e mercado; quatro dependentes; t agrupado por empresa, por data e pelos dois), desempenho fora da amostra e comparações nas mesmas observações"),
        ("Limitações", "O que a base não resolve e como tratar no texto"),
    ], columns=["Aba", "Conteúdo"])
    r = write_table(ws, guide, r, widths={"Aba": 58, "Conteúdo": 14}, wrap_cols=("Conteúdo",))
    ws.column_dimensions["B"].width = 80
    r = section(ws, r, "Arquivos de origem")
    r = para(ws, r, "data/exports/mestrado_didatico_v17_20261030: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "
                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json e LEIA_ME_BASE_DIDATICA_V17.md. Estimação: "
                    "data/audits/estimacao_v17_20261030/v17 (grade, mesma_amostra e analises; python -m marketdata estimate examples/estimate_v17.json). "
                    "Trava e análises: data/audits/didatico_v17_20261030 (trava_v17.json, celulas_alteradas_v17.csv, comparacao_resultados_v17_v16_2.json, "
                    "t_agrupamentos_principais_v17.csv), data/audits/didatico_v15_4_20261028 (documento_observacao_versao_anterior_v15_4.csv) e "
                    "data/audits/didatico_v15_2_20261026 (companhias_poucas_observacoes_v15_2.csv, revisoes_conhecidas_por_linha_v15_2.csv). Painel contábil: "
                    "data/audits/v17_20261030 (comparacao_v17_v16_2.json: toda célula alterada tem causa; a v16.2 em data/audits/v16_2_20261030); capitalização: "
                    "data/research/ff3_capitalizacao_v17_20261030; curadoria: data/audits/v17_20261030/curadoria; formação: data/audits/formacao_v17_20261030 (trava_formacao_v17.json). "
                    "O FCO antes da ponte está em data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030. Esta planilha é gerada por "
                    "data/audits/didatico_v17_20261030/gerar_excel_estudo_v17.py.", ncols=2, height=60)

    # 2. Números-chave
    ws = wb.create_sheet("Números-chave")
    r = title(ws, "Números-chave da amostra", "Contagens da amostra principal; a amostra comum é a das linhas completas no modelo ampliado; mercado: linhas completas no conjunto mercado")
    year = b.assign(ano=pd.to_datetime(b.formation_date).dt.year).groupby("ano").agg(
        observacoes=("company_id", "size"), empresas=("company_id", "nunique"), comum=("complete_ampliado", "sum"),
        mercado=("complete_mercado", "sum"), novas=("new_v12", "sum")).reset_index()
    year.columns = ["Ano da formação", "Observações", "Empresas", "Na amostra comum", "No conjunto mercado", "De companhias novas da v12"]
    r = section(ws, r, "Por ano da data de formação")
    r = write_table(ws, year, r, formats={c: "#,##0" for c in year.columns[1:]},
                    widths={"Ano da formação": 18, "Observações": 14, "Empresas": 14, "Na amostra comum": 18, "No conjunto mercado": 18, "De companhias novas da v12": 18})
    per = b.groupby("split").agg(observacoes=("company_id", "size"), empresas=("company_id", "nunique"), mercado=("complete_mercado", "sum")).reset_index()
    per["split"] = per.split.map({"construction": "Construção (até 2019)", "test": "Teste (2020 em diante)"})
    per.columns = ["Período", "Observações", "Empresas", "No conjunto mercado"]
    r = section(ws, r, "Por período")
    r = write_table(ws, per, r, formats={"Observações": "#,##0", "Empresas": "#,##0", "No conjunto mercado": "#,##0"}, set_widths=False)
    r = section(ws, r, f"Mudança em relação à {PREVIOUS} (trava)")
    chg = pd.DataFrame([(f"Linhas na {PREVIOUS}", lock["linhas_v11_4"]), ("Linhas que entram", sum(lock_new.values())),
                        *[(f"   {LOCK_CAUSES.get(k, k)}", v) for k, v in lock_new.items()],
                        ("Linhas que saem", len(lock_out)), (f"Linhas na {VERSION}", lock["linhas_v12"]),
                        (f"Companhias na {PREVIOUS}", lock["companhias_v11_4"]), (f"Companhias na {VERSION}", lock["companhias_v12"]),
                        ("Diferenças sem causa classificada", unexplained)], columns=["Item", "Quantidade"])
    r = write_table(ws, chg, r, formats={"Quantidade": "#,##0"}, set_widths=False)
    macro = macro.rename(columns={"macro_sector": "Macrossetor", "companies": "Empresas", "observations": "Observações", "sectors": "Setores"})
    r = section(ws, r, "Por macrossetor")
    r = write_table(ws, macro, r, formats={"Empresas": "#,##0", "Observações": "#,##0"}, set_widths=False)
    sec = sector[["sector", "original_companies", "selected_companies", "selected_observations"]].fillna(0).sort_values("selected_observations", ascending=False)
    sec.columns = ["Setor (CVM)", "Empresas no universo", "Empresas na amostra", "Observações na amostra"]
    r = section(ws, r, "Por setor")
    write_table(ws, sec, r, formats={c: "#,##0" for c in sec.columns[1:]}, set_widths=False)
    for col, width in zip("ABCDEF", (46, 16, 16, 18, 18, 18)):
        ws.column_dimensions[col].width = width

    # 3. Critérios
    ws = wb.create_sheet("Critérios")
    r = title(ws, "Critérios de inclusão e exclusão", "Regras aplicadas a todas as empresas; nenhuma foi escolhida pelo resultado econométrico")
    reliable = filters.loc[filters.step == "fora_do_periodo_confiavel_da_companhia", "removed"]
    d1_names = "Ambev S.A. e IMC na v12, Rumo na v12.1"
    via_rows = b[b.maturity_via_predecessor]
    criteria = [
        ("Universo", f"Companhias abertas não financeiras do universo documentado (round17: {br(len(universe))} companhias, {br(int(universe.included.sum()))} "
                     "incluídas), negociadas na B3 de 2011 a 2026."),
        ("Financeiras", "Excluídas (bancos, seguradoras e similares): a estrutura contábil não é comparável aos indicadores do estudo."),
        ("Histórico documental (v12)", f"Sem exigência ex post de cinco DFP e cinco anos de ITR: a regra usava informação posterior à formação. "
                                       f"{br(len(new_universe))} companhias entram por essa mudança e pelas antecessoras do D1 (new_v12); "
                                       f"{br(new_rows.company_id.nunique())} têm linhas na base ({br(len(new_rows))} linhas). Na v14 a base principal "
                                       "não tem regra de maturação (cenário com_maturacao_4)."),
        ("Lucro obrigatório", "A linha só entra com lucro líquido TTM observado; prejuízos e zeros são preservados."),
        ("Recuperação judicial", "Companhias em recuperação judicial ficam na amostra (evita viés de sobrevivência)."),
        ("Identidade do emissor", "Cada linha usa demonstrações e ações do mesmo emissor (CNPJ). Papéis de outro emissor não são ligados; a janela que começa "
                                  f"depois da extinção do emissor fica fora (Smiles S.A., 30/06/2017). A decisão D1 ({d1_names}) liga cada período de ticker à sua "
                                  f"emissora, pelo ISIN; na v12.1 a maturação da sucessora conta as formações da antecessora (Ambev antiga, IMC Holdings, AES "
                                  f"Tietê SA); na v14, sem regra de maturação na principal, isso só vale nos cenários com_maturacao_4 (cenário "
                                  f"com_maturacao_4_sem_antecessora: {br(len(via_rows))} linhas na principal entram só por isso). Na v12.1 a Rumo usa a ação própria ALLL3 até 2015 e o RAIL3 desde 13/03/2017; o RUMO3 de "
                                  f"2015 a 2017 é da Rumo Logística, que entra na v16 com as próprias demonstrações (DFP 2013-2015, ITR 2014-2016) e o "
                                  f"RUMO3 ({br(len(rumo_rows))} linhas na principal; marca new_v16, cenário sem_novas_v16). A conversão RUMO3 → RAIL3 de 1 "
                                  "para 1 está documentada no IPE da CVM: os betas da Rumo S.A. depois de 13/03/2017 usam os meses do RUMO3 (correção 5 "
                                  "da formação, nas sucessoras, e a v17 acrescenta 5 pares com relação de troca em documento, nos sinais e na liquidez: " + ", ".join(f"{names_of.get(s, s)} ← {names_of.get(p, p)}" for s, p in SUCCESSIONS) + "). "
                                  + (f"Posições fora do período confiável da companhia: {br(int(reliable.iloc[0]))}." if len(reliable) else "")),
        ("Datas de formação", f"Fim de cada trimestre civil, de {first_date} a {last_date} ({dates_n} datas), iguais para todas as companhias."),
        ("Informação disponível", f"Só demonstrações recebidas pela CVM até a formação (sem informação futura); idade máxima de {config['maximum_statement_age_days']} dias."),
        ("Revisões contábeis (v15.2; v15.4)", "Convenção do primeiro divulgado, por referência: cada trimestre tem a versão entregue "
                                       "primeiro entre as que ficam, e esse valor vale nas formações seguintes. Vale para os trimestres "
                                       "anteriores do TTM e também para o próprio documento da observação quando a companhia não entrega "
                                       "o período seguinte a tempo e a mesma referência volta a ser a observação: "
                                       f"{br(obsdoc['casos_na_base'])} linhas da base (" "Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026" "). Nas demais, o documento da observação "
                                       "é a versão mais recente entregue até a formação. Uma versão posterior entregue antes da formação não "
                                       f"substitui o valor: {br(int(b.revisao_conhecida_nao_usada.sum()))} linhas "
                                       "(marca revisao_conhecida_nao_usada; cenário sem_revisao_conhecida_nao_usada). Usar a última versão "
                                       "disponível também só usaria informação conhecida na data: é escolha metodológica, não correção. Erros "
                                       "comprovados (versão substituída antes da primeira formação, trimestre que não fecha com o próprio "
                                       "acumulado, escala trocada) saem do painel."),
        ("Período principal (decisão de 28/10/2026)", "Adotado: o recorte contínuo desde 31/03/2012 (amostra desde_2012; cenário sem_formacoes_2011; "
                                      "abrir_no_gretl.inp termina com ela ativa). 2011 tem só "
                                      f"{br(int(b.formacao_2011.sum()))} linhas e nenhuma em 31/12/2011; o Fama-MacBeth já não usa essas "
                                      f"datas, e uma linha de 2011 ({low_2011['name']}, PL/ativo de {br(float(low_2011.equity_assets_pct))}%) sozinha leva a correlação entre PL/ativo e dívida/ativo do "
                                      f"ampliado de {br(corr_2012, 2)} para {br(corr_all, 2)}. A base completa fica preservada, como robustez."),
        ("Erros-padrão (decisão de 28/10/2026)", "Adotado: o t principal é o agrupado por empresa e por data (t_duplo, Cameron, Gelbach e "
                                                 "Miller) no MQO com efeito de data e nos efeitos fixos, e o de Newey-West no Fama-MacBeth; o "
                                                 f"valor-p é o da t de Student com G − 1 graus de liberdade ({dates_main} datas: valor crítico "
                                                 f"{br(critical, 2)}). O t por empresa fica como comparação com as versões anteriores."),
        ("Versão contábil (decisão de 28/10/2026)", "Mantida a convenção do primeiro divulgado por referência (aba Critérios, Revisões "
                                                    "contábeis), com o efeito medido pelo cenário sem_revisao_conhecida_nao_usada."),
        ("Papel e liquidez", "Uma ação por companhia e data: ON > PN > Unit, com presença de ao menos 95% dos pregões (negócios da B3) e um ano de "
                             "listagem. Só quando nenhum papel da companhia passa nessa regra vale o nível flexível (v14): " + "presença de pelo menos 90% e pelo menos 182 dias de listagem, "
                             f"com a presença medida na janela que o papel tem ({br(int(b.liquidez_flexivel.sum()))} linhas, marca "
                             "liquidez_flexivel; cenário liquidez_v13). O nível flexível nunca troca o papel de uma linha da regra principal. "
                             "full_history verdadeiro quer dizer histórico suficiente para o nível que escolheu o papel: no nível flexível, "
                             "não necessariamente 12 meses completos."),
        ("Retorno", "Retorno de 3 meses da entrada (primeiro pregão após a formação) à saída, com proventos; correções documentadas e verificadas quando o provedor falha."),
        ("Retornos ajustados (v12)", "Retorno menos Rf e a exposição aos fatores do NEFIN na janela (CAPM: mercado; FF3: mercado, SMB e HML), com betas estimados "
                                     f"antes da formação (24 a 60 meses). Sem valor quando falta o beta ou a saída passa de {nefin_end} (fim do NEFIN)."),
        ("Conjunto mercado (v17)", "As regressoras do ampliado sem ln do ativo, mais ln do valor de mercado, ln(B/M), momento 12-1 e beta CAPM, todos conhecidos na formação "
                                   "(complete_mercado). O B/M usa o PL dos controladores (2.03 − 2.03.09; 2.03 do individual em escopo individual), porque o valor de mercado só cobre a "
                                   "controladora, e fica nulo com esse PL menor ou igual a zero. A especificação anterior (B/M em nível, PL total, dois tamanhos) é robustez: "
                                   "complete_mercado_anterior e bm_pl_total. A troca é posterior aos resultados, e assim está declarada em docs/pesquisa/ESPECIFICACAO_V17.md."),
        ("Valor de mercado (v15.3)", "Ações em circulação do documento da CVM disponível na data vezes o preço. Quando a quantidade vem 1000 vezes "
                                     "(ou 100 vezes) fora, com o preço contínuo e sem evento de capital, ela é corrigida pela potência de 10 "
                                     f"(capitalização v15.3; marca capitalizacao_corrigida, {br(int(b.capitalizacao_corrigida.sum()))} linhas com as da v12.3). "
                                     "O portão de qualidade alerta formações vizinhas cujo valor muda cerca de 100 ou 1000 vezes além do retorno."),
        ("Valor de mercado (v17)", f"Curadoria por documento entregue até a formação: {br(cap_rows)} linhas corrigidas na capitalização v17 (classe PN fora da soma, quantidade reconstruída, FRE "
                                   f"defasado, campo do formulário, marca capitalizacao_v17_corrigida). As outras {br(len(b) - cap_rows)} linhas não foram conferidas uma a uma: o portão compara com a "
                                   "série de capitalização (capitalizacao_referencia) e procura excursões de quantidade."),
        ("Maturação (v14)", "Sem regra na principal (decisão do pesquisador de 19/10/2026, mantida na v14.1 e na v15): TTM e ativo médio já "
                            "carregam o histórico que os indicadores pedem. A regra da v13 (4 formações anteriores elegíveis) é o cenário "
                            "com_maturacao_4. A avaliação fora da amostra conta o histórico ex ante."),
        ("Três medidas de histórico (v14.1)", "Tempo de listagem na formação (formation_date - occurrence_start; a liquidez exige um ano ou "
                                              "182 dias no nível flexível), histórico disponível na formação (prior_eligible_formations; a "
                                              "maturação da v13 exigia 4) e observações finais da companhia (company_rows_main; ex post, só "
                                              "descreve o painel). Por companhia: data/audits/didatico_v15_1_20261026/historico_por_companhia_v15_1.csv; companhias com menos de 20 linhas, com a classe (listagem curta no período ou listada com exclusões): data/audits/didatico_v15_2_20261026/companhias_poucas_observacoes_v15_2.csv."),
        ("Painel contábil (v16)", "Rodada contábil inteira refeita com as correções da revisão de 28/10/2026: totais do DFC comparáveis entre métodos "
                                  "conferidos no escopo efetivo, janela substituída da JBS (2016-03), escopos do ITR 2026 da TIM e o crescimento pelo "
                                  "comparativo individual (TIM S.A. 1T21 a 3T21, Unicasa 2T13), lidos no PDF. Achado novo: na primeira consolidação, o "
                                  "comparativo consolidado do período anterior vinha zerado e era lido como zero real (inflava TTM e crescimento). As "
                                  "regras desses comparativos ficam em dois blocos: os conferidos no PDF e os mecânicos (mesmo padrão, sem leitura "
                                  "do PDF), que podem ser recusados juntos. Nos saldos, o comparativo anulado por essas regras continua "
                                  "acionando a regra da v14 do saldo individual do ano anterior (correção 7, chave "
                                  "prior_year_balance_zero_comparative_rules; marca ativo_anterior_individual), como o zero acionava. Toda "
                                  "célula diferente da v15.1 tem causa (comparacao_v16_v15_1.json)."),
        ("Painel contábil (v16.1)", "Rodada contábil refeita com a política de escopo v16.1: 12 entradas antigas de equivalência individual "
                                    "(primeira consolidação, sem controlada no período comparativo, e acumulado corrente igual nos dois escopos) "
                                    "passam a cobrir também o DFC, a DVA e a DRA da mesma janela, que o bloco dos comparativos zerados da v16 "
                                    "anulava. O FCO TTM e as variáveis do DFC e da DVA dessas companhias voltam a ter valor (Unipar, Sabesp, EMAE, "
                                    "Priner, TIM, Pet Center e Méliuz). Os saldos seguem a regra da v14 do saldo individual (correção 7). Toda "
                                    "célula diferente da v16 tem causa (data/audits/v16_1_20261029/comparacao_v16_1_v16.json)."),
        ("Painel contábil (v16.2)", "Rodada contábil refeita com a política de escopo v16.2: mais 7 entradas antigas de equivalência individual "
                                    "restritas à DRE passam a cobrir os fluxos da mesma janela (Raia Drogasil, Locamerica, Bemobi e Boa Safra: "
                                    "os documentos do ano comparativo só têm o individual), e o ITR 1T16 da Raia Drogasil ganha entrada nova "
                                    "(consolidação desde 01/10/2015, aquisição da 4Bio). O FCO TTM e o crescimento da receita da Raia no 1T16 e "
                                    "no 3T16 voltam a ter valor; nas outras, só as comparações do FCO com o ano anterior no painel. TIM 2021 e "
                                    "Sendas 2018 não foram estendidas. Toda célula diferente da v16.1 tem causa "
                                    "(data/audits/v16_2_20261030/comparacao_v16_2_v16_1.json)."),
        ("Painel contábil (v17)", "Rodada contábil refeita com o detector de comparativos zerados, a política de escopo e o catálogo de controles v8, as correções de escala de Springer e IGB e a "
                                  "conta 2.03.09. Toda célula diferente da v16.2 tem causa (data/audits/v17_20261030/comparacao_v17_v16_2.json)."),
        ("FCO e ponte (v17)", f"O TTM do FCO soma trimestres de bases diferentes depois de uma reclassificação do DFC. Três níveis (decisão do pesquisador de 30/10/2026): {br(int(level_n.get(1, 0)))} demonstrações "
                              f"com o FCO trocado pela ponte em base única, que confere com o reapresentado com erro de até 1,5 pp do ativo ({br(fco_sub)} linhas na base; marca cfo_ponte_substituida); "
                              f"{br(int(level_n.get(2, 0)))} com FCO NA, sem valor conhecido na data que confira ({br(fco_na)} linhas; marca cfo_ponte_na); {br(int(level_n.get(3, 0)))} como estavam. "
                              "A base com os valores antigos é data/exports/mestrado_didatico_v17_fco_antes_ponte_20261030."),
        ("Correções de valor (v16)","Valores tornados nulos na base por evidência documental: giro do ativo da Padtec em 31/12/2016 (formação "
                                     "31/03/2017) e FCO e FCO/ativo da RJ Capital em 31/03/2013 (formação 30/06/2013), com o valor original "
                                     "preservado em value_corrections."),
        ("Winsorização", "Indicadores e retornos winsorizados a 1% e 99% em cada data de formação, só com valores admissíveis; originais preservados."),
        ("Construção e teste", "Construção: formações até 2019; teste fora da amostra: 2020 em diante."),
        ("Mínimo de 20 observações", "Não é critério: é cenário de sensibilidade (contado na principal ou na comum)."),
    ]
    r = section(ws, r, "Regras")
    r = write_table(ws, pd.DataFrame(criteria, columns=["Critério", "Regra"]), r, widths={"Critério": 26, "Regra": 110}, wrap_cols=("Regra",))
    r = section(ws, r, "Funil de exclusões (posições empresa × data da formação)")
    r = para(ws, r, f"Ponto de partida: {br(int(filters.remaining.iloc[0] + filters.removed.iloc[0]))} posições empresa × data das companhias do universo "
                    "com demonstração. Cada linha retira as posições pelo primeiro motivo que se aplica; a última coluna mostra quantas empresas restam.", ncols=6, height=32)
    funnel = filters.assign(etapa=filters.step.map(FILTER_LABELS).fillna(filters.step))[["etapa", "explanation", "removed", "remaining", "companies"]]
    funnel.columns = ["Etapa", "O que retira", "Retiradas", "Restantes", "Empresas restantes"]
    write_table(ws, funnel, r, formats={"Retiradas": "#,##0", "Restantes": "#,##0", "Empresas restantes": "#,##0"},
                widths={"Etapa": 26, "O que retira": 110, "Retiradas": 12, "Restantes": 12, "Empresas restantes": 18}, wrap_cols=("Etapa", "O que retira"))

    # 4. Dicionário
    ws = wb.create_sheet("Dicionário")
    r = title(ws, "Dicionário das variáveis", "Colunas da aba Base; 'wins.' = winsorizada a 1% e 99% por data de formação")
    rows = []
    for v, label, _ in BASE_COLUMNS:
        if v in dmap.index:
            d = dmap.loc[v]
            definition, unit = d.get("definition"), d.get("unit")
            original = v[: -len("_winsor")] if v.endswith("_winsor") else None
            if original in dmap.index:  # the winsorized copy keeps the meaning and the unit of the original
                definition = f"{dmap.loc[original, 'definition']}; versão winsorizada a 1% e 99% em cada data de formação"
                unit = dmap.loc[original, "unit"]
            if not definition and v in EXTRA_DEFINITIONS:
                definition, _, unit = EXTRA_DEFINITIONS[v]
            rows.append((label, v, d.get("gretl_name"), definition, d.get("formula"), unit, d.get("limitation")))
        else:
            definition, formula, unit = EXTRA_DEFINITIONS.get(v, ("", "", ""))
            rows.append((label, v, None, definition, formula, unit, None))
    dic = pd.DataFrame(rows, columns=["Coluna (aba Base)", "Variável", "Nome no Gretl", "Definição", "Fórmula", "Unidade", "Limitação"])
    write_table(ws, dic, r, widths={"Coluna (aba Base)": 28, "Variável": 26, "Nome no Gretl": 16, "Definição": 60, "Fórmula": 40, "Unidade": 16, "Limitação": 55},
                wrap_cols=("Definição", "Fórmula", "Limitação", "Coluna (aba Base)"))
    ws.freeze_panes = "B5"

    # 5. Base
    ws = wb.create_sheet("Base")
    data = b[[v for v, _, _ in BASE_COLUMNS]].copy()
    for v, _, fmt in BASE_COLUMNS:
        if fmt == "dd/mm/yyyy":
            data[v] = pd.to_datetime(data[v]).dt.tz_localize(None).dt.normalize()
        if data[v].dtype == bool:
            data[v] = data[v].map({True: "sim", False: "não"})
    data["split"] = data.split.map({"construction": "construção", "test": "teste"})
    data = data.sort_values(["name", "formation_date"]).reset_index(drop=True)
    for j, (v, label, _) in enumerate(BASE_COLUMNS, 1):
        ws.cell(row=1, column=j, value=label)
        ws.cell(row=2, column=j, value=v)
    style_header(ws, 1, len(BASE_COLUMNS), height=42)
    style_header(ws, 2, len(BASE_COLUMNS), fill=S_FILL, color=NAVY, bold=False, height=16)
    for c in range(1, len(BASE_COLUMNS) + 1):
        ws.cell(row=2, column=c).font = Font(name=FONT, size=8, italic=True, color=NAVY)
    fmts = [f for _, _, f in BASE_COLUMNS]
    for i, row in enumerate(data.itertuples(index=False), 3):
        for j, value in enumerate(row, 1):
            if value is not None and not isinstance(value, str) and pd.isna(value):
                value = None
            elif isinstance(value, pd.Timestamp):
                value = value.to_pydatetime()
            cell = ws.cell(row=i, column=j, value=value)
            if fmts[j - 1] != "@":
                cell.number_format = fmts[j - 1]
    for j, (v, label, _) in enumerate(BASE_COLUMNS, 1):
        ws.column_dimensions[get_column_letter(j)].width = {"name": 34, "sector": 30, "macro_sector": 24, "price_source": 24, "company_id": 15}.get(v, 13)
    ws.freeze_panes = "E3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(BASE_COLUMNS))}{len(data) + 2}"

    # 6. Descritivas
    ws = wb.create_sheet("Descritivas")
    r = title(ws, "Estatísticas descritivas", "Variáveis winsorizadas da amostra principal (pontos percentuais, exceto ln, book-to-market, beta e giro)")
    names = {"return_future_pct_winsor": "Retorno 3 meses wins. (%)", "roa_pct_winsor": "ROA wins. (%)", "equity_assets_pct_winsor": "PL/Ativo wins. (%)",
             "ln_assets": "ln(Ativo)", "cfo_assets_pct_winsor": "FCO/Ativo wins. (%)", "revenue_growth_pct_winsor": "Cresc. receita wins. (%)",
             "debt_assets_pct_winsor": "Dívida/Ativo wins. (%)", "cash_assets_pct_winsor": "Caixa/Ativo wins. (%)", "asset_turnover_winsor": "Giro do ativo wins.",
             "ln_me": "ln(Valor de mercado)", "ln_bm_winsor": "ln(B/M) wins.", "bm_winsor": "Book-to-market wins.", "bm_pl_total_winsor": "B/M com PL total wins.", "mom_pct_winsor": "Momento 12-1 wins. (%)",
             "beta_capm_winsor": "Beta CAPM wins.", "ret_capm_pct_winsor": "Retorno ajustado CAPM wins. (pp)", "ret_ff3_pct_winsor": "Retorno ajustado FF3 wins. (pp)"}
    dd = desc.assign(variable=desc.variable.map(names).fillna(desc.variable)).rename(columns={
        "variable": "Variável", "count": "N", "mean": "Média", "std": "Desvio-padrão", "min": "Mínimo", "50%": "Mediana", "max": "Máximo"})
    r = write_table(ws, dd, r, formats={**{c: "0.00" for c in dd.columns[2:]}, "N": "#,##0"}, widths={"Variável": 32})
    r = section(ws, r, "Colinearidade (fator de inflação da variância)")
    # v15.5: um VIF por conjunto (collinearity_sets), nas linhas completas do conjunto, sem as dependentes
    vv = vif.assign(set=vif.set.map(dict(SETS)).fillna(vif.set), variable=vif.variable.map(names).fillna(vif.variable),
                    transformation=vif.transformation.map({"levels": "níveis", "demeaned_date": "desvios da média da data",
                                                           "demeaned_company": "desvios da média da empresa"}).fillna(vif.transformation))[
        ["set", "transformation", "variable", "vif", "n"]].rename(columns={"set": "Conjunto", "variable": "Variável", "transformation": "Transformação",
                                                                           "vif": "VIF", "n": "N"})
    r = write_table(ws, vv, r, formats={"VIF": "0.00", "N": "#,##0"}, set_widths=False)
    cm = corr.set_index("variable")
    regs = vif[vif.transformation == "levels"]
    above = regs[regs.vif >= 5]
    note = "VIF abaixo de 5 indica colinearidade baixa entre as regressoras; base completa, cada conjunto nas suas linhas completas."
    if len(above):
        note += " Em níveis, " + ", ".join(sorted({f"{names.get(v, v)} ({dict(SETS).get(c, c)}, {br(x, 2)})" for c, v, x in zip(above.set, above.variable, above.vif)})) + " passa de 5."
    vp = vif_periodo[vif_periodo.transformacao == "nivel"].groupby(["periodo", "conjunto"]).vif.max()
    note += (f" Desde 2012 (período principal), o maior VIF do ampliado cai de {br(float(vp['completa', 'ampliado']), 2)} para "
             f"{br(float(vp['desde_2012', 'ampliado']), 2)}: uma linha de 2011 ({low_2011['name']}, PL/ativo de {br(float(low_2011.equity_assets_pct))}%) faz a colinearidade entre PL/ativo "
             f"e dívida/ativo; no mercado, sem ln do ativo, ele fica em {br(float(vp['desde_2012', 'mercado']), 2)} (vif_por_periodo.csv da estimação).")
    para(ws, r, note, ncols=6, height=60)

    # 7. Correlações
    ws = wb.create_sheet("Correlações")
    r = title(ws, "Correlações de Pearson", "Variáveis winsorizadas, amostra principal")
    cc = corr.copy()
    cc["variable"] = cc.variable.map(names).fillna(cc.variable)
    cc.columns = ["Variável"] + [names.get(c, c) for c in corr.columns[1:]]
    end = write_table(ws, cc, r, formats={c: "0.00" for c in cc.columns[1:]}, widths={c: 16 for c in cc.columns}, band=False)
    ws.column_dimensions["A"].width = 32
    rng = f"B{r + 1}:{get_column_letter(len(cc.columns))}{r + len(cc)}"
    ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=-1, start_color="C55A11", mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                       end_type="num", end_value=1, end_color="2F5597"))
    regressors = [c for c in cm.columns if c not in ("return_future_pct_winsor", "ret_capm_pct_winsor", "ret_ff3_pct_winsor")]
    rr = cm.loc["return_future_pct_winsor", regressors].abs()
    para(ws, end, f"Azul: correlação positiva; laranja: negativa. A maior correlação, em módulo, do retorno de 3 meses com um indicador é {br(rr.max(), 2)} "
                  f"({names.get(rr.idxmax(), rr.idxmax())}), o esperado para retornos de curto prazo.", ncols=8)

    # 8. Cenários
    ws = wb.create_sheet("Cenários")
    r = title(ws, "Cenários de sensibilidade", "Cada cenário refaz a preparação inteira com uma regra alterada")
    main_n = int(sens.loc[sens.scenario == "main", "observations"].iloc[0])
    sc = sens.assign(desc=sens.scenario.map(SCENARIOS), diff=sens.observations - main_n,
                     media=sens.get("mean_return_pct"))[["scenario", "desc", "observations", "companies", "diff", "media"]]
    sc.columns = ["Cenário", "O que muda", "Observações", "Empresas", "Diferença para a principal", "Retorno médio com as linhas adicionais (%)"]
    r = write_table(ws, sc, r, formats={"Observações": "#,##0", "Empresas": "#,##0", "Diferença para a principal": "+#,##0;-#,##0;0",
                                        "Retorno médio com as linhas adicionais (%)": "0.00"},
                    widths={"Cenário": 36, "O que muda": 80, "Observações": 13, "Empresas": 11, "Diferença para a principal": 16,
                            "Retorno médio com as linhas adicionais (%)": 18}, wrap_cols=("O que muda",))
    para(ws, r, "Os filtros diretos do Gretl (smpl ... --restrict) só retiram linhas marcadas; para reproduzir um cenário use estes números (sensibilidade.csv). O mínimo de 20 é contado na "
                "amostra principal ou dentro da comum. sem_escala é a correção de escala documental da v12. Os valores antigos do FCO estão na base paralela, não aqui: sem_cfo_ponte só "
                "conta as linhas sem a marca. O cenário gpa_20201231_asai3_mar21 troca só o retorno de uma linha (+39,27% no lugar de +42,52%), sem mudar a amostra.", ncols=5, height=45)

    # 8b. Qualidade
    ws = wb.create_sheet("Qualidade")
    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate['situacao']} · marcas por linha, sem exclusão da amostra principal · trava contra a v16.2")
    r = section(ws, r, "Checagens automáticas (marketdata quality-gate)")
    rows = [(group, CHECK_LABELS.get(c["checagem"], c["checagem"]), c["situacao"], c["descricao"]) for group, checks in gate["checagens"].items() for c in checks]
    qg = pd.DataFrame(rows, columns=["Entrega", "Checagem", "Situação", "O que confere"])
    qg["Entrega"] = qg.Entrega.map({"base": "base", "painel": "painel v12"}).fillna(qg.Entrega)
    r = write_table(ws, qg, r, widths={"Entrega": 14, "Checagem": 40, "Situação": 10, "O que confere": 100}, wrap_cols=("O que confere",))
    scale = next((c for c in gate["checagens"]["base"] if c["checagem"] == "escala_na_base"), {})
    r = para(ws, r, "ok: a regra vale; alerta: para leitura (não bloqueia); falha: a entrega não seria publicada. O alerta de escala descreve o painel inteiro "
                    f"({br(scale.get('linhas_suspeitas_no_painel', 0))} linhas de {br(scale.get('empresas_suspeitas', 0))} empresas); a base tem "
                    f"{br(scale.get('linhas_suspeitas_na_base', 0))} linhas com escala suspeita.", ncols=4, height=32)
    r = section(ws, r, "Marcas de qualidade na amostra principal (v11.4)")
    def scen_n(name):
        return int(sens.loc[sens.scenario == name, "observations"].iloc[0]) if name and (sens.scenario == name).any() else None
    marks = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), scen_n("sem_" + f)) for f in FLAGS],
                         columns=["Marca", "Coluna", "Linhas", "Empresas", "Observações no cenário sem a marca"])
    r = write_table(ws, marks, r, formats={"Linhas": "#,##0", "Empresas": "#,##0", "Observações no cenário sem a marca": "#,##0"},
                    widths={"Marca": 40, "Coluna": 30, "Linhas": 10, "Empresas": 10, "Observações no cenário sem a marca": 22})
    r = section(ws, r, "Marcas das correções da v12")
    formation = marks_summary["marcas_na_formacao"]
    unchanged = marks_summary["marcadas_sem_mudanca_de_valor_contra_v11_2"]
    v12m = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), formation.get(f), unchanged.get(f),
                          scen_of_flag.get(f), scen_n(scen_of_flag.get(f))) for f in V12_MARKS],
                        columns=["Marca", "Coluna", "Linhas na base", "Empresas na base", "Linhas na formação", "Na formação sem mudança de valor contra a v11.2",
                                 "Cenário", "Observações no cenário"])
    r = write_table(ws, v12m, r, formats={c: "#,##0" for c in ["Linhas na base", "Empresas na base", "Linhas na formação",
                                                                "Na formação sem mudança de valor contra a v11.2", "Observações no cenário"]}, set_widths=False)
    r = para(ws, r, f"Linhas na formação: as {br(marks_summary['linhas_da_formacao'])} linhas da formação v12 (antes dos filtros da base), das quais "
                    f"{br(marks_summary['linhas_com_marca'])} com alguma marca. A marca registra a hipótese ou correção na trilha de alguma regressora; "
                    "quando o valor não mudou contra a v11.2, a correção só documenta a rota. regra_completa_cotahist acrescenta linhas em vez de retirar.", ncols=6, height=45)
    sources = next(c for c in gate["checagens"]["base"] if c["checagem"] == "fontes_retorno")
    r = section(ws, r, "Fontes do retorno")
    src = pd.DataFrame(list(sources["por_resultado"].items()), columns=["Conferência Yahoo × B3", "Linhas"])
    r = write_table(ws, src, r, formats={"Linhas": "#,##0"}, set_widths=False)
    r = para(ws, r, f"{br(sources['fonte_unica'])} retornos ({br(sources['fonte_unica_pct'], 1)}%) têm uma fonte só (Yahoo ou B3).", ncols=4)
    r += 1
    r = section(ws, r, "Marcas da v12.1")
    v121 = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), s, scen_n(s)) for f, s in
                         [("transicao_ifrs16", "sem_transicao_ifrs16"), ("maturity_via_predecessor", "sem_maturacao_antecessora")]],
                        columns=["Marca", "Coluna", "Linhas na base", "Empresas na base", "Cenário", "Observações no cenário"])
    r = write_table(ws, v121, r, formats={c: "#,##0" for c in ["Linhas na base", "Empresas na base", "Observações no cenário"]}, set_widths=False)
    ifrs = marks_summary["v12_1"]["transicao_ifrs16"]
    r = para(ws, r, f"transicao_ifrs16: a demonstração da formação e a de 12 meses antes estão em regimes de arrendamento diferentes (adoção do CPC 06 (R2)/IFRS 16 "
                    f"por todas as companhias), mesma regra para todas; na formação, {br(ifrs['linhas_da_formacao'])} linhas de {br(ifrs['companhias'])} companhias. "
                    "maturity_via_predecessor: a linha só completa as quatro formações anteriores com as da antecessora do D1.", ncols=6, height=45)
    r = section(ws, r, "Marcas da v17")
    v17m = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()), s, scen_n(s)) for f, s in
                         [("cfo_ponte_substituida", "sem_cfo_ponte"), ("cfo_ponte_na", "sem_cfo_ponte_na"), ("ttm_rotas_divergentes", "sem_ttm_rotas_divergentes"),
                          ("capitalizacao_v17_corrigida", "sem_capitalizacao_v17_corrigida"), ("sucessao_v17", "sem_sucessao_v17")]],
                        columns=["Marca", "Coluna", "Linhas na base", "Empresas na base", "Cenário", "Observações no cenário"])
    r = write_table(ws, v17m, r, formats={c: "#,##0" for c in ["Linhas na base", "Empresas na base", "Observações no cenário"]}, set_widths=False)
    r = section(ws, r, "Cenários com linhas adicionais")
    added = extra[extra.replaces_main_row.isna()].groupby("scenario", sort=False).agg(linhas=("company_id", "size"), empresas=("company_id", "nunique"), retorno=("return_future_pct", "mean")).reset_index()
    added["scenario"] = added.scenario.map(SCENARIOS).fillna(added.scenario)
    added.columns = ["Cenário", "Linhas adicionadas", "Empresas", "Retorno médio das linhas adicionadas (%)"]
    r = write_table(ws, added, r, formats={"Linhas adicionadas": "#,##0", "Empresas": "#,##0", "Retorno médio das linhas adicionadas (%)": "0.00"},
                    set_widths=False, wrap_cols=("Cenário",))
    r = section(ws, r, f"Trava contra a {PREVIOUS} (chave empresa × data de formação)")
    r = para(ws, r, f"{PREVIOUS}: {br(lock['linhas_v11_4'])} linhas de {br(lock['companhias_v11_4'])} companhias; {VERSION}: {br(lock['linhas_v12'])} linhas de "
                    f"{br(lock['companhias_v12'])} companhias. Entram {br(sum(lock_new.values()))} linhas e saem {br(len(lock_out))}, todas com causa na trava da formação; "
                    f"células sem causa nas linhas comuns: {lock['celulas_alteradas_por_causa']['outra']} (trava_v17.json, celulas_alteradas_v17.csv).", ncols=6, height=32)
    r = para(ws, r, f"A {VERSION} refaz painel, formação e base. A trava-mestra (marketdata/validation/delivery_lock.py) confere célula a célula, com causa lida fora da base e limite de "
                    "magnitude, e recalcula as cópias winsorizadas e as contagens por companhia em vez de aceitá-las por causa.", ncols=6, height=44)
    if len(contax):
        c0 = contax.iloc[0]
        r = para(ws, r, f"{names_of.get('BR_CVM_019100', 'Contax')} {dbr(c0.formation_date)}: retorno corrigido na formação v12 (correcao_v12), mas a linha fica "
                        f"fora da base: primeira exclusão '{contax_excl}' ({contax_why.lower()})" + (", com o retorno observado." if c0.return_status_3m == "observed" else
                                                              f" (estado do retorno: {c0.return_status_3m})."), ncols=6, height=32)
    if len(elet):
        r = para(ws, r, "Correção de retorno que faz a linha entrar: " + "; ".join(f"{names_of.get(c, c)} {dbr(d)}" for c, d in zip(elet.company_id, elet.formation_date))
                        + f" (fonte do preço na base: {', '.join(sorted(set(b.loc[b.company_id.isin(elet.company_id) & b.formation_date.isin(pd.to_datetime(elet.formation_date)), 'price_source'])))}).", ncols=6)
    cells = pd.DataFrame([(LOCK_CAUSES.get(k, k), k, v) for k, v in lock["celulas_alteradas_por_causa"].items()], columns=["Causa", "Código", "Células alteradas"])
    r = section(ws, r + 1, "Células alteradas nas linhas comuns, por causa")
    write_table(ws, cells, r, formats={"Células alteradas": "#,##0"}, set_widths=False)
    for col, width in zip("ABCDEFGH", (44, 34, 16, 16, 18, 22, 26, 16)):
        ws.column_dimensions[col].width = width

    # 9. Empresas
    ws = wb.create_sheet("Empresas")
    r = title(ws, "Cobertura por empresa", "Observações de cada empresa na amostra principal")
    info = b.sort_values("formation_date").groupby("company_id").agg(ticker=("ticker", "last"), sector=("sector", "last"), macro=("macro_sector", "last"),
                                                                      comum=("complete_ampliado", "sum"), mercado=("complete_mercado", "sum"),
                                                                      nova=("new_v12", "max"), nova16=("new_v16", "max"),
                                                                      primeira=("formation_date", "min"), ultima=("formation_date", "max")).reset_index()
    ff = firms[["company_id", "name", "observations"]].merge(info, on="company_id", how="left").sort_values("name")
    ff["primeira"] = pd.to_datetime(ff.primeira).dt.tz_localize(None)
    ff["ultima"] = pd.to_datetime(ff.ultima).dt.tz_localize(None)
    ff["nova"] = ff.nova.map({True: "sim", False: "não"})
    ff["nova16"] = ff.nova16.map({True: "sim", False: "não"})
    ff = ff[["name", "company_id", "ticker", "sector", "macro", "observations", "comum", "mercado", "nova", "nova16", "primeira", "ultima"]]
    ff.columns = ["Empresa", "Código interno", "Ticker (última data)", "Setor (CVM)", "Macrossetor", "Observações", "Na amostra comum",
                  "No conjunto mercado", "Nova na v12", "Nova na v16", "Primeira formação", "Última formação"]
    write_table(ws, ff, r, formats={"Observações": "#,##0", "Na amostra comum": "#,##0", "No conjunto mercado": "#,##0",
                                    "Primeira formação": "dd/mm/yyyy", "Última formação": "dd/mm/yyyy"},
                widths={"Empresa": 40, "Código interno": 15, "Ticker (última data)": 12, "Setor (CVM)": 36, "Macrossetor": 26, "Observações": 12,
                        "Na amostra comum": 14, "No conjunto mercado": 14, "Nova na v12": 10, "Nova na v16": 10, "Primeira formação": 14,
                        "Última formação": 14})
    ws.freeze_panes = f"B{r + 1}"
    ws.auto_filter.ref = f"A{r}:L{r + len(ff)}"

    # 9b. Hipóteses (família declarada antes de estimar)
    ws = wb.create_sheet("Hipóteses")
    r = title(ws, "Família de hipóteses e regra de leitura", "8 testes fixados antes de estimar (docs/pesquisa/ESPECIFICACAO_V17.md); amostra desde 2012, retorno de 3 meses winsorizado")
    family_table = pd.read_csv(EST.parent / "leitura_familia_v17.csv")
    r = section(ws, r, "Regra: resultado do trabalho só com as três condições ao mesmo tempo")
    for text in ("1. p ajustado de Benjamini-Hochberg abaixo de 5% na família.", "2. Sinal e significância a 10% com a dependente bruta.",
                 "3. Sinal mantido na robustez do conjunto: no mercado, a especificação anterior; no ampliado, limites refeitos no conjunto e macrossetor × data, nas duas."):
        r = para(ws, r, text, ncols=8, height=18)
    r += 1
    hypothesis_names = {"roa_pct_winsor": "ROA", "cfo_assets_pct_winsor": "FCO/ativo", "mom_pct_winsor": "Momento 12-1", "ln_bm_winsor": "ln(B/M)"}
    shown = pd.DataFrame({"Hipótese": family_table.hipotese, "Variável": family_table.variavel.map(hypothesis_names), "Conjunto": family_table.conjunto, "Modelo": family_table.modelo.map({"mqo_efeito_data": "MQO com efeito de data", "fama_macbeth": "Fama-MacBeth"}),
                          "Coeficiente": family_table.coef, "t": family_table.t, "p": family_table.p, "p BH": family_table.p_bh, "p Holm": family_table.p_holm, "Coef. bruta": family_table.coef_bruta, "p bruta": family_table.p_bruta,
                          "1. BH": family_table.condicao_1_bh.map({True: "sim", False: "não"}), "2. Bruta": family_table.condicao_2_bruta.map({True: "sim", False: "não"}),
                          "3. Robustez": family_table.condicao_3_robustez.map({True: "sim", False: "não"}), "Leitura": family_table.leitura})
    r = write_table(ws, shown, r, {c: "0.0000" for c in ("Coeficiente", "p", "p BH", "p Holm", "Coef. bruta", "p bruta")} | {"t": "0.00"}, {"Modelo": 24, "Leitura": 24, "Variável": 15})
    r = para(ws, r, "Os dados já tinham sido vistos: a família reduz a escolha a partir daqui, mas não torna o estudo virgem. A troca para ln(B/M) e um só tamanho é posterior aos resultados da v16.2, e as "
                    "26 datas fora da amostra já tinham sido reportadas (a especificação traz a declaração completa). Tamanho e efeitos fixos ficam fora da família; ln_me e ln_assets nos efeitos fixos são mecânicos e não são lidos.", ncols=8, height=62)

    # 10. Resultados
    ws = wb.create_sheet("Resultados")
    r = title(ws, "Resultados da estimação (descritivos)", "Dependentes winsorizadas; amostra desde 2012 (principal); t principal agrupado por empresa e data "
                                                          "(Fama-MacBeth: Newey-West), p pela t de Student")
    models = {"mqo_efeito_data": "MQO com efeito de data", "efeitos_fixos_companhia_data": "Efeitos fixos de empresa e data", "fama_macbeth": "Fama-MacBeth"}
    oos = {"mqo_agrupado": "MQO agrupado", "efeitos_fixos": "Efeitos fixos", "fama_macbeth": "Fama-MacBeth"}
    dep_label = dict(DEPS) | {"bruto": "Retorno bruto"}
    set_label = dict(SETS) | {"mercado_anterior": "mercado anterior"}
    ins = inside[inside.amostra == "desde_2012"]
    nn = ins.groupby(["conjunto", "dependente"]).n.first().unstack()[[d for d, _ in DEPS]].reindex([s for s, _ in SETS]).reset_index()
    nn["conjunto"] = nn.conjunto.map(set_label)
    nn.columns = ["Conjunto"] + [f"N: {dep_label[d]}" for d, _ in DEPS]
    r = section(ws, r, "Observações por conjunto e dependente (dentro da amostra)")
    r = write_table(ws, nn, r, formats={c: "#,##0" for c in nn.columns[1:]}, set_widths=False)
    r = para(ws, r, f"CAPM e FF3 têm menos linhas: sem beta anterior à formação ou com saída depois de {nefin_end} (fim dos fatores do NEFIN). "
                    "O conjunto mercado é o ampliado sem ln do ativo, mais ln do valor de mercado, ln(B/M), momento 12-1 e beta CAPM.", ncols=8, height=32)
    for conj, label in SETS:
        x = ins[(ins.dependente == "retorno") & (ins.conjunto == conj)]
        x = x.assign(modelo=x.modelo.map(models), variavel=x.variavel.map(names).fillna(x.variavel))[["modelo", "variavel", "coef", "t_principal", "p_principal", "t", "n", "companhias"]]
        x.columns = ["Modelo", "Variável", "Coeficiente", "t principal", "p-valor (t de Student)", "t por empresa", "N", "Empresas"]
        r = section(ws, r, f"Dentro da amostra: conjunto {label}, retorno de 3 meses, desde 2012")
        r = write_table(ws, x, r, formats={"Coeficiente": "0.000", "t principal": "0.00", "p-valor (t de Student)": "0.000", "t por empresa": "0.00",
                                            "N": "#,##0", "Empresas": "#,##0"}, set_widths=False)
    tt = ins.pivot_table(index=["conjunto", "modelo", "variavel"], columns="dependente", values="t_principal", sort=False).reset_index()
    tt["conjunto"] = pd.Categorical(tt.conjunto, [s for s, _ in SETS])
    tt["modelo"] = pd.Categorical(tt.modelo, list(models))
    tt = tt.sort_values(["conjunto", "modelo"], kind="stable")
    tt = tt.assign(conjunto=tt.conjunto.astype(str).map(set_label), modelo=tt.modelo.astype(str).map(models), variavel=tt.variavel.map(names).fillna(tt.variavel))
    tt = tt[["conjunto", "modelo", "variavel"] + [d for d, _ in DEPS]]
    tt.columns = ["Conjunto", "Modelo", "Variável"] + [f"t: {l}" for _, l in DEPS]
    r = section(ws, r, "t principal das regressoras pelas quatro dependentes (dentro da amostra, desde 2012)")
    r = write_table(ws, tt, r, formats={c: "0.00" for c in tt.columns[3:]}, set_widths=False)
    same_ibov = ins.pivot_table(index=["conjunto", "modelo", "variavel"], columns="dependente", values="t")
    gap = float((same_ibov["retorno"] - same_ibov["excesso_ibov"]).abs().max())
    r = para(ws, r, f"Nos três modelos, o retorno e o excesso sobre o Ibovespa dão a mesma estatística t das regressoras (maior diferença {br(gap, 4)}): "
                    "o efeito de data e o corte transversal por data do Fama-MacBeth absorvem o Ibovespa, comum a todas as empresas na data.", ncols=8, height=32)
    out = outside[outside.amostra == "desde_2012"]
    y = out.pivot_table(index=["conjunto", "modelo", "minimo_treino"], columns="dependente", values="r2_fora", sort=False) * 100
    yn = out.pivot_table(index=["conjunto", "modelo", "minimo_treino"], columns="dependente", values="n", sort=False)
    y = y[[d for d, _ in DEPS]].join(yn[["retorno", "capm"]].rename(columns={"retorno": "n_ret", "capm": "n_capm"})).reset_index()
    y["conjunto"] = pd.Categorical(y.conjunto, [s for s, _ in SETS])
    y["modelo"] = pd.Categorical(y.modelo, list(oos))
    y = y.sort_values(["conjunto", "minimo_treino", "modelo"], kind="stable")
    y = y.assign(conjunto=y.conjunto.astype(str).map(set_label), modelo=y.modelo.astype(str).map(oos))
    y.columns = ["Conjunto", "Modelo", "Mínimo de linhas"] + [f"R² fora (%): {l}" for _, l in DEPS] + ["Previsões: retorno e excesso", "Previsões: CAPM e FF3"]
    r = section(ws, r, "Fora da amostra (janela expansiva, teste de 2020 em diante; referência: média histórica)")
    r = write_table(ws, y, r, formats={**{c: "0.00" for c in y.columns[3:7]}, "Previsões: retorno e excesso": "#,##0", "Previsões: CAPM e FF3": "#,##0"},
                    set_widths=False)
    z = same[same.amostra == "completa"].copy()
    z["par"] = pd.Categorical(z.par, ["basico_x_ampliado", "ampliado_x_mercado"])
    z["dependente"] = pd.Categorical(z.dependente, [d for d, _ in DEPS])
    z = z.sort_values(["par", "dependente"], kind="stable")
    z = z.assign(par=z.par.astype(str).map({"basico_x_ampliado": "básico × ampliado", "ampliado_x_mercado": "ampliado × mercado"}),
                 dependente=z.dependente.astype(str).map(dep_label), modelo=z.modelo.map(oos), d=z.delta_r2 * 100,
                 aplicacao_minimo=z.aplicacao_minimo.map({"so_teste": "só no teste", "treino_e_teste": "no treino e no teste"}))[
        ["par", "dependente", "minimo_treino", "aplicacao_minimo", "modelo", "n", "d", "dm_p", "cw_p"]]
    z.columns = ["Par (menor × maior)", "Dependente", "Mínimo de linhas", "Aplicação do mínimo", "Modelo", "Previsões", "Ganho de R² do conjunto maior (pp)",
                 "Diebold-Mariano (p)", "Clark-West (p)"]
    r = section(ws, r, "Conjuntos aninhados nas mesmas observações (linhas completas no conjunto mercado; amostra completa, a única desta comparação)")
    r = write_table(ws, z, r, formats={"Previsões": "#,##0", "Ganho de R² do conjunto maior (pp)": "0.00", "Diebold-Mariano (p)": "0.000", "Clark-West (p)": "0.000"},
                    set_widths=False)
    # robustness: ROA t without the new companies of the v12 and without Rumo Logística (v16)
    for sample, who in (("sem_novas_v12", "as novas da v12"), ("sem_novas_v16", f"a {rumo_name} (v16)")):
        rb = inside[(inside.variavel == "roa_pct_winsor") & inside.amostra.isin(["completa", sample])]
        rb = rb.pivot_table(index=["dependente", "conjunto", "modelo"], columns="amostra", values=["t", "n"], sort=False)
        rb.columns = [f"{a}_{s}" for a, s in rb.columns]
        rb = rb.reset_index()
        rb["dependente"] = pd.Categorical(rb.dependente, [d for d, _ in DEPS])
        rb["conjunto"] = pd.Categorical(rb.conjunto, [s for s, _ in SETS])
        rb["modelo"] = pd.Categorical(rb.modelo, list(models))
        rb = rb.sort_values(["dependente", "conjunto", "modelo"])
        rb = rb.assign(dependente=rb.dependente.astype(str).map(dep_label), conjunto=rb.conjunto.astype(str).map(set_label), modelo=rb.modelo.astype(str).map(models))
        rb = rb[["dependente", "conjunto", "modelo", "t_completa", f"t_{sample}", "n_completa", f"n_{sample}"]]
        rb.columns = ["Dependente", "Conjunto", "Modelo", "t do ROA: completa", f"t do ROA: sem {who}", "N: completa", f"N: sem {who}"]
        r = section(ws, r, f"Robustez: ROA sem {who} (dentro da amostra, base completa)")
        r = write_table(ws, rb, r, formats={"t do ROA: completa": "0.00", f"t do ROA: sem {who}": "0.00", "N: completa": "#,##0", f"N: sem {who}": "#,##0"},
                        set_widths=False)
    # v15.3: t agrupado por empresa (o de antes), por data e pelos dois, no MQO com efeito de data e nos efeitos fixos
    tc = tclu[tclu.amostra == "desde_2012"].copy()
    tc["conjunto"] = pd.Categorical(tc.conjunto, [s for s, _ in SETS])
    tc = tc.sort_values(["conjunto", "modelo", "variavel"], kind="stable")
    tc = tc.assign(conjunto=tc.conjunto.astype(str).map(set_label), modelo=tc.modelo.map(models), variavel=tc.variavel.map(lambda v: names.get(v, v)),
                   perde=tc.perde_5pc_com_duplo.map({True: "sim", False: ""}))[["conjunto", "modelo", "variavel", "coef", "t", "t_data", "t_duplo", "perde"]]
    tc.columns = ["Conjunto", "Modelo", "Variável", "Coeficiente", "t: empresa", "t: data", "t: empresa e data", "Deixa de ser significativo a 5%"]
    r = section(ws, r, "Agrupamento dos erros-padrão: retorno, desde 2012, winsorização 1/99 (o t por empresa, para comparar)")
    r = write_table(ws, tc, r, formats={"Coeficiente": "0.0000", "t: empresa": "0.00", "t: data": "0.00", "t: empresa e data": "0.00"}, set_widths=False)
    r = para(ws, r, f"Em toda a grade, {br(clu['significativos_5pc']['companhia'])} de {br(clu['coeficientes'])} coeficientes do MQO e dos efeitos fixos "
                    f"são significativos a 5% com o agrupamento por empresa, {br(clu['significativos_5pc']['data'])} por data e "
                    f"{br(clu['significativos_5pc']['companhia_e_data'])} pelos dois; o t duplo é, na mediana, {br(clu['razao_mediana_t_duplo_sobre_t'], 2)} "
                    "do t por empresa. O Fama-MacBeth já trata a correlação entre empresas na data (um corte transversal por data).", ncols=8, height=45)
    # tabela principal, magnitudes e inferência robusta (analises do módulo; v16: bootstrap também nos efeitos fixos)
    tp = principal.assign(conjunto=principal.conjunto.map(set_label), modelo=principal.modelo.map(models), variavel=principal.variavel.map(lambda v: names.get(v, v)))
    tp = tp[["conjunto", "modelo", "variavel", "coef", "t_principal", "p_principal_student", "t", "n", "r2", "r2_incremental"]]
    tp.columns = ["Conjunto", "Modelo", "Variável", "Coeficiente", "t principal", "p (t de Student)", "t por empresa", "N", "R²", "R² incremental"]
    r = section(ws, r, f"Tabela principal ({VERSION}): desde 2012, retorno de 3 meses, winsorização 1/99, variante base")
    r = write_table(ws, tp, r, formats={"Coeficiente": "0.0000", "t principal": "0.00", "p (t de Student)": "0.000", "t por empresa": "0.00", "N": "#,##0",
                                        "R²": "0.000", "R² incremental": "0.0000"}, set_widths=False)
    r = para(ws, r, "t principal: agrupado por empresa e data nos modelos em painel, Newey-West (1 defasagem) no Fama-MacBeth; p pela t de Student com "
                    "G − 1 graus de liberdade. R² total no MQO (com as dummies de data), within nos efeitos fixos; o incremental é o que as regressoras "
                    "acrescentam às dummies de data.", ncols=8, height=45)
    mg = magnitudes[magnitudes.modelo == "mqo_efeito_data"].assign(conjunto=lambda x: x.conjunto.map(set_label), variavel=lambda x: x.variavel.map(lambda v: names.get(v, v)))
    mg = mg[["conjunto", "variavel", "coef", "dp_dentro_da_data", "efeito_1dp_pp", "p_principal_student"]]
    mg.columns = ["Conjunto", "Variável", "Coeficiente (MQO)", "Desvio-padrão dentro da data", "Efeito de 1 dp (pp no trimestre)", "p (t de Student)"]
    r = section(ws, r, "Magnitude econômica: efeito de um desvio-padrão dentro da data (MQO com efeito de data, desde 2012)")
    r = write_table(ws, mg, r, formats={"Coeficiente (MQO)": "0.0000", "Desvio-padrão dentro da data": "0.00", "Efeito de 1 dp (pp no trimestre)": "0.00",
                                        "p (t de Student)": "0.000"}, set_widths=False)
    r = para(ws, r, f"Para comparar: o desvio-padrão do retorno dentro da data é de {br(float(magnitudes.dp_retorno_dentro_da_data.iloc[0]), 1)} pp no trimestre.", ncols=8)
    bt = boot.merge(dk[["conjunto", "modelo", "variavel", "t_dk_L0", "t_dk_L1", "t_dk_L3"]], on=["conjunto", "modelo", "variavel"], how="left")
    bt["modelo"] = pd.Categorical(bt.modelo, ["mqo_efeito_data", "efeitos_fixos_companhia_data"])
    bt["conjunto"] = pd.Categorical(bt.conjunto, [s for s, _ in SETS])
    bt = bt.sort_values(["modelo", "conjunto"], kind="stable")
    bt = bt.assign(modelo=bt.modelo.astype(str).map(models), conjunto=bt.conjunto.astype(str).map(set_label),
                   variavel=bt.variavel.map(lambda v: names.get(v, v)))[
        ["modelo", "conjunto", "variavel", "t_data", "p_data_normal", "p_bootstrap", "t_dk_L0", "t_dk_L1", "t_dk_L3"]]
    bt.columns = ["Modelo", "Conjunto", "Variável", "t por data", "p (normal)", "p (wild bootstrap por data)", "t Driscoll-Kraay L0",
                  "t Driscoll-Kraay L1", "t Driscoll-Kraay L3"]
    r = section(ws, r, "Inferência robusta do MQO com efeito de data e dos efeitos fixos (desde 2012): wild cluster bootstrap por data e Driscoll-Kraay")
    r = write_table(ws, bt, r, formats={c: "0.00" for c in ("t por data", "t Driscoll-Kraay L0", "t Driscoll-Kraay L1", "t Driscoll-Kraay L3")}
                    | {"p (normal)": "0.000", "p (wild bootstrap por data)": "0.000"}, set_widths=False)
    r = para(ws, r, f"Wild cluster bootstrap restrito por data, pesos de Webb, {br(int(boot.replicas.iloc[0]))} réplicas, semente fixa, os mesmos pesos "
                    "para os dois modelos de um conjunto. Nos efeitos fixos (novo na v16), cada réplica refaz a dupla projeção da empresa e da data. "
                    "Driscoll-Kraay com núcleo de Bartlett, sem fator de amostra pequena.", ncols=8, height=32)
    ot = oos_tests[(oos_tests.minimo_treino == 0)].assign(conjunto=lambda x: x.conjunto.map(set_label), modelo=lambda x: x.modelo.map(oos))
    ot = ot[["conjunto", "modelo", "alvo", "r2_fora", "clark_west_t", "ic_medio", "ic_t", "long_short_medio_pp", "long_short_t", "datas"]]
    ot.columns = ["Conjunto", "Modelo", "Alvo", "R² fora", "Clark-West (t)", "IC de Spearman médio", "t do IC", "Long-short Q5−Q1 (pp)", "t do long-short", "Datas"]
    r = section(ws, r, "Fora da amostra, desde 2012 (teste de 2020 em diante): Clark-West, IC por data e carteira long-short por quintil da previsão")
    r = write_table(ws, ot, r, formats={"R² fora": "0.0000", "Clark-West (t)": "0.00", "IC de Spearman médio": "0.000", "t do IC": "0.00",
                                        "Long-short Q5−Q1 (pp)": "0.00", "t do long-short": "0.00", "Datas": "#,##0"}, set_widths=False)
    r = para(ws, r, "Alvo winsorizado: o retorno cortado pela seção cruzada da própria data (o corte usa a seção realizada, igual para o modelo e a "
                    "referência); bruto: return_future_pct sem corte. O IC mede a ordenação das empresas na data; o R² fora da amostra mede o nível.",
             ncols=8, height=32)
    for col, width in zip("ABCDEFGHIJ", (32, 30, 26, 18, 18, 16, 18, 16, 16, 14)):
        ws.column_dimensions[col].width = width

    # reading, every number from the files
    def tval(dep, conj, model, var="roa_pct_winsor", col="t_principal"):
        s = ins[(ins.dependente == dep) & (ins.conjunto == conj) & (ins.modelo == model) & (ins.variavel == var)]
        return float(s[col].iloc[0])
    t_b = {m: tval("retorno", "basico", m) for m in models}
    signif = [m for m in models if tval("retorno", "basico", m, col="p_principal") < 0.05]
    reading = [f"Desde 2012, t principal. ROA, modelo básico, retorno: t = {br(t_b['mqo_efeito_data'], 2)} no MQO com efeito de data, {br(t_b['fama_macbeth'], 2)} no Fama-MacBeth "
               f"e {br(t_b['efeitos_fixos_companhia_data'], 2)} com efeitos fixos de empresa. "
               + ("A relação vem das diferenças entre empresas, não da variação de cada empresa ao longo do tempo."
                  if tval("retorno", "basico", "efeitos_fixos_companhia_data", col="p_principal") >= 0.05 and len(signif) == 2 else
                  f"Significativo a 5% em {len(signif)} dos 3 modelos.")]
    mk = ins[(ins.dependente == "retorno") & (ins.conjunto == "mercado") & (ins.variavel.isin(["ln_me", "ln_bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]))]
    sig_mk = mk[mk.p_principal < 0.05]
    reading.append("Conjunto mercado, retorno: " + ("; ".join(f"{names.get(v, v)} com t = {br(t, 2)} ({models[m]})" for v, m, t in zip(sig_mk.variavel, sig_mk.modelo, sig_mk.t_principal))
                                                    if len(sig_mk) else "nenhuma regressora de mercado significativa a 5% pela t de Student")
                   + f". O ROA no conjunto mercado tem t = {br(tval('retorno', 'mercado', 'mqo_efeito_data'), 2)} (MQO) e "
                     f"{br(tval('retorno', 'mercado', 'fama_macbeth'), 2)} (Fama-MacBeth).")
    for dep in ("capm", "ff3"):
        reading.append(f"{dep_label[dep]}: ROA do básico com t = {br(tval(dep, 'basico', 'mqo_efeito_data'), 2)} (MQO) e {br(tval(dep, 'basico', 'fama_macbeth'), 2)} "
                       f"(Fama-MacBeth), N = {br(int(ins[(ins.dependente == dep) & (ins.conjunto == 'basico')].n.iloc[0]))}.")
    pos = int((out.r2_fora > 0).sum())
    reading.append(f"Fora da amostra, {'nenhuma' if pos == 0 else pos} das {len(out)} especificações (3 conjuntos × 3 modelos × 3 mínimos × 4 dependentes) "
                   f"{'tem' if pos <= 1 else 'têm'} R² positivo; o maior R² é {br(out.r2_fora.max() * 100, 2)}%. O acerto do sinal fica entre "
                   f"{br(out.acerto_sinal.min() * 100, 1)}% e {br(out.acerto_sinal.max() * 100, 1)}%. Na grade inteira, {br(oos_v15_3['r2_positivos'])} de "
                   f"{br(oos_v15_3['especificacoes'])} especificações têm R² positivo, o maior é {br(oos_v15_3['r2_maximo'] * 100, 2)}% e a mediana é "
                   f"{br(oos_v15_3['quantis_r2']['p50'] * 100, 2)}%: valores perto de zero, que não mostram capacidade preditiva relevante sobre a "
                   "média histórica.")
    reading.append(f"Agrupamento: com o t duplo e a t de Student, {br(clu['principais']['significativos_duplo'])} dos {br(clu['principais']['coeficientes'])} "
                   f"coeficientes em painel da especificação principal (desde 2012, retorno) são significativos a 5%, contra "
                   f"{br(clu['principais']['significativos_companhia'])} com o t por empresa.")
    t0 = oos_tests[(oos_tests.minimo_treino == 0) & (oos_tests.alvo == "winsorizado")]
    best_ic = t0.sort_values("ic_t", ascending=False).iloc[0]
    reading.append(f"Fora da amostra (desde 2012): o R² fica perto de zero ou negativo, mas o IC de Spearman médio por data chega a "
                   f"{br(float(best_ic.ic_medio), 3)} (t = {br(float(best_ic.ic_t), 2)}, {oos[best_ic.modelo]}, conjunto {set_label[best_ic.conjunto]}): "
                   "alguma ordenação das empresas na data, sem previsão do nível do retorno. Clark-West: maior t "
                   f"{br(float(t0.clark_west_t.max()), 2)}.")
    zc = same[same.amostra == "completa"]
    for par, label in (("basico_x_ampliado", "básico × ampliado"), ("ampliado_x_mercado", "ampliado × mercado")):
        p = zc[zc.par == par]
        dm = p[p.dm_p < 0.05]
        cw = p[p.cw_p < 0.05]
        reading.append(f"Mesmas observações, {label}: ganho de R² positivo em {int((p.delta_r2 > 0).sum())} de {len(p)} comparações; Diebold-Mariano rejeita "
                       f"a 5% em {len(dm)}" + (f" ({int((dm.delta_r2 < 0).sum())} com o conjunto maior pior)" if len(dm) else "")
                       + f"; Clark-West rejeita em {len(cw)}" + (f" ({', '.join(sorted(set(cw.dependente.map(dep_label))))})" if len(cw) else "") + ".")
    fe_boot = boot[(boot.modelo == "efeitos_fixos_companhia_data") & (boot.p_bootstrap < 0.05)]
    reading.append("Efeitos fixos com o wild bootstrap por data (v16): " + ("; ".join(f"{names.get(v, v)} ({set_label[c]}, p = {br(p, 3)})"
                                                                                for c, v, p in zip(fe_boot.conjunto, fe_boot.variavel, fe_boot.p_bootstrap))
                                                                      if len(fe_boot) else "nenhum coeficiente significativo a 5%") + ".")
    gap_main = decomp["maior_diferenca"]
    reading.append(f"Efeito dos dados da {VERSION}: a amostra completa contra a da {PREVIOUS}, nos {br(decomp['especificacoes'])} coeficientes dos conjuntos básico e ampliado, muda o coeficiente "
                   f"em no máximo {br(gap_main['coef'], 4)} e o t duplo em no máximo {br(gap_main['t_duplo'], 2)} (comparacao_resultados_v17_v16_2.json). O conjunto mercado tem outra "
                   "especificação: a decomposição fica na estimação da especificação anterior sobre a base v17.")
    if "p_holm" in principal:
        fam = principal[principal.p_holm.notna()]
        reading.append(f"Família declarada antes de estimar ({len(fam)} testes, docs/pesquisa/ESPECIFICACAO_V17.md): {int((fam.p_holm < 0.05).sum())} significativos a 5% por Holm e "
                       f"{int((fam.p_bh < 0.05).sum())} por Benjamini-Hochberg.")
    reading.append("Os resultados são descritivos: sem custos de transação. A grade de especificações é robustez (curva de especificação), "
                   "não base para escolher modelos pela significância; a tabela principal foi fixada antes, por decisão do pesquisador.")
    r = section(ws, r, "Leitura")
    for text in reading:
        r = para(ws, r, "• " + text, ncols=8, height=32)

    # 11. Limitações
    q = {f: int(b[f].sum()) for f in FLAGS}
    limitations = [
        ("Comparabilidade", "A curadoria de eventos societários (fusões, aquisições, cisões) é parcial; marca e cenário sem_quebra_comparabilidade."),
        ("Hipóteses contábeis", "Individual presumido, TTM de trimestres aceitos e continuidade sem ponte são hipóteses declaradas, com marcas e cenários."),
        ("Correções da v12", "Escala, lucro dos controladores, escopo por operando, tolerância de 0,5%, rota fiscal de março, Cemig, Camil, Mills e redatação "
                             "são correções ou hipóteses rotuladas: " + ", ".join(f"{f} ({br(int(b[f].sum()))})" for f in V12_MARKS if f.startswith("v12_"))
                             + " linhas na base. Cada uma tem o seu cenário sem_*, menos Mills, cujo cenário saiu na v17 (a coluna fica)."),
        ("Proventos", "A série B3 reinveste o provento no ex; as reconstruções documentais o somam em caixa. A diferença costuma ser de décimos de ponto."),
        ("Séries curtas", f"{short_series} companhias têm menos de 20 linhas; não devem ser apresentadas como séries longas. Nos efeitos fixos pesam pouco."),
        ("Universo sem os cinco anos", f"Sem o requisito ex post entram {len(new_universe)} companhias, {new_rows.company_id.nunique()} com linhas "
                                       f"({br(len(new_rows))}); o cenário sem_novas_v12 ({br(scen_n('sem_novas_v12'))} observações) e a amostra "
                                       "sem_novas_v12 da estimação medem o efeito."),
        ("Eletropaulo 30/06/2018", "Entra na v12 pela correção de retorno documental (correcao_v12)." if len(elet) else
                                   "Fora por quebra de ajuste sem retorno validado."),
        ("Incorporações", "A identidade do emissor é a convenção vigente (D1): cada período de ticker fica com a sua emissora (Ambev, IMC e, na v12.1, Rumo). "
                          f"Na v12.1 a maturação conta as formações da antecessora ({br(len(via_rows))} linhas; cenário sem_maturacao_antecessora); a Rumo Logística "
                          "(antecessora da Rumo S.A. de 2015 a 2017) entra na v16 como emissora própria, e desde a v17 a contagem da maturação alinha os "
                          f"{pairs_n} pares de sucessão. A continuidade econômica no retorno continua só como "
                          "sensibilidade (Smiles)."),
        (f"{rumo_name} (v16)", f"{br(len(rumo_rows))} linhas na principal, das quais {br(int(rumo_rows.complete_mercado.sum()))} no conjunto mercado: "
                               "não há capitalização documental do FF3 para ela, e o B/M fica nulo. O registro foi cancelado na CVM em 19/12/2016 "
                               "(incorporação pela Rumo S.A.), antes do último pregão do RUMO3 (10/03/2017): as formações posteriores têm a marca "
                               f"janela_apos_cancelamento_registro ({br(int(rumo_rows.janela_apos_cancelamento_registro.sum()))} linhas). As marcas fixas "
                               "das correções da v12 (tabela da v12.4) ficam falsas para ela, como para toda linha nova desde a v14. Cenário sem_novas_v16."),
        ("Comparativos zerados (v16 a v16.2)", "Na primeira consolidação, o comparativo consolidado do período anterior podia vir zerado nos "
                                               "dados abertos e era lido como zero real, o que inflava TTM e crescimento. Desde a v16 essas contas "
                                               "saem por regra: uma parte conferida no PDF e um bloco mecânico do mesmo padrão, sem leitura do PDF "
                                               "(causas curadoria_pdf e comparativo_zerado_mecanico em data/audits/v16_20261028/comparacao_v16_v15_1.json). "
                                               "O bloco mecânico torna o valor NA, não o corrige. A v16.1 recupera o valor onde o individual do "
                                               "mesmo documento é equivalente (12 entradas estendidas aos fluxos): Sabesp 2024-06 e 2024-09 e TIM "
                                               "2023-06 voltam ao ampliado e ao mercado. A v16.2 estende mais 7 entradas restritas à DRE (ano "
                                               "comparativo só individual) e cria a da Raia 1T16: Raia Drogasil 2016-03 e 2016-09 (formações de "
                                               "30/06 e 31/12/2016) voltam ao ampliado e ao mercado. TIM 2021 (FiberCo) e Sendas 2018 (sem "
                                               "documento) ficam NA. A v17 troca a regra por um detector mecânico com critério único, e Raia 2012 e Mater Dei voltam com alerta de comparabilidade (Mater Dei 2021-12 fica NA)."),
        ("Transição do IFRS 16", f"Em {br(int(b.transicao_ifrs16.sum()))} linhas o ativo médio e o ativo de 12 meses antes misturam o regime de arrendamento "
                                 "anterior e o do IFRS 16 (todas as companhias, 2019 e alguns exercícios não civis em 2020); o efeito de data absorve o que é "
                                 "comum; cenário sem_transicao_ifrs16."),
        ("Contax 31/12/2019", "Entra na v12.1 pela correção de sucessão com direitos (LIQO3 > ATMP3 mais os direitos LIQO1 no preço mínimo); "
                              "as duas pontas são de lote fora do padrão (BDI 07); marca direito_no_preco_minimo_ate_1pp."),
        ("Sinais de mercado (v12.2)", f"Momento e betas usam a série mensal com as correções de eventos: meses da série B3 quando o Yahoo diverge "
                                      f"mais de 5 pp e meses de janelas corrigidas sem reconstrução fora do beta. {br(int(b.sinal_mercado_ajustado.sum()))} linhas "
                                      f"têm o sinal ajustado; {br(int((b.mom_adjustment == 'restrito').sum()))} ficam sem momento. Meses anteriores a 2010 "
                                      "não têm série B3 de referência. Cenário sem_sinal_mercado_ajustado."),
        ("Capitalização (v12.2)", "As 7 diferenças entre o FF3 e os documentos da CVM foram conciliadas: 5 explicadas por eventos posteriores ao "
                                  "documento, 1 sem efeito e 1 corrigida (Copel 31/03/2026, dupla contagem das PN convertidas). A sensibilidade "
                                  "da regressão muda o t de ln_me e B/M só na terceira casa; cenário sem_capitalizacao_pos_documento."),
        ("Capitalização (v12.3)", f"O detector sistemático achou erros de quantidade de ações no FF3: {br(int(b.capitalizacao_corrigida.sum()))} linhas corrigidas "
                                  "por potência de 10 ou pela unit da Iguatemi (CSN Mineração 03/2026, Iguatemi 2021-2022 e outras) e 14 com valor de mercado restrito (saltos que revertem "
                                  "com quantidade sem evento ou preço repetido de classe ilíquida, e casos examinados). Escolha metodológica: as ON de Gol (1/35), "
                                  f"Azul (1/75) e Track & Field (1/10) pela razão de direitos econômicos ({br(int(b.capitalizacao_direitos_economicos.sum()))} linhas); "
                                  "a convenção do FF3 é a variante convencao_ff3 da estimação."),
        ("B/M com patrimônio <= 0 (v12.3)", "Decisão do pesquisador: B/M nulo com patrimônio menor ou igual a zero (Fama-French); essas linhas saem só do "
                                           "conjunto mercado. A variante bm_com_pl_negativo da estimação mantém o patrimônio negativo, como na v12.2."),
        ("Setor por predominância (v12.3)", "Os emissores sem setor principal no cadastro passam ao setor do segmento com mais de 50% da receita líquida nas "
                                            "demonstrações anuais: São Carlos e BR Properties (imobiliário), CSU (informática), Dexxos (química), Atom (educação) e "
                                            "Embpar até 09/2023 (comércio). OSX, GPS e RJ Capital continuam sem setor principal."),
        ("Pontas e barras pela B3 (v12.4 e v13)", "O Yahoo divide os volumes antigos pelos grupamentos posteriores e arredonda a zero (PDG); "
                                                "uma ponta do retorno (v12.4) e uma barra mensal do momento e do beta (v13) contam como negociadas "
                                                "também com negócio do papel na B3 no pregão. O preço continua o ajustado do Yahoo."),
        ("Painel contábil v13", "Totais do DFC comparáveis entre os métodos direto e indireto (salvo 13 escopos com totais divergentes); "
                                "operando reapresentado aceito quando todos os operandos são posteriores (decisão do pesquisador; algumas células "
                                "passam a NA por rotas divergentes, nenhuma regressora da base); datas e valores corrigidos por evidência "
                                "documental (Camil, Jalles, BrasilAgro, PetroRecôncavo) e controles do balanço pelo código vigente (Fleury, Vittia)."),
        ("Painel contábil v14", "Uma linha restrita do mesmo período deixa de bloquear a rota quando os operandos são válidos e do mesmo documento "
                                "ou de um posterior (marca contexto_restrito_superado); na passagem do individual ao consolidado, o ativo médio usa o "
                                "saldo individual do ano anterior quando o consolidado falta ou veio como zero no comparativo (decisão do pesquisador; "
                                "marca ativo_anterior_individual). Cada uma tem o seu cenário."),
        ("Liquidez e maturação (v14)", "Decisões do pesquisador de 19/10/2026, mantidas na v14.1 e na v15: sem regra de maturação na "
                                       "principal (cenário com_maturacao_4) e liquidez afrouxada só como nível flexível (cenário liquidez_v13). "
                                       "Das 26 companhias novas da v14, a maioria tem menos de 8 observações finais. Na v15 sai o cenário "
                                       "dos critérios anteriores (decisão do pesquisador): a base v15 é a amostra principal."),
        ("Capitalização por units (v14.1)", "Nos meses em que só a unit negocia, cada ação vale o preço da unit dividido pelas ações da unit "
                                            "(Santos Brasil, Taesa, Alupar, Somos; marca capitalizacao_unit). É hipótese econômica, não preço "
                                            "observado; afeta só ln_me e B/M. Na Alupar a ON negocia ~18% acima de unit/3 e a PN ~9% abaixo: "
                                            "o valor de mercado fica ~10% abaixo do das classes (ln_me ~0,10 menor, B/M ~11% maior). Cenários "
                                            "sem_capitalizacao_unit e sem_capitalizacao_unit_alupar."),
        ("Capitalização documental (v15)", "Azul 2018-03 e 2026-03: o valor de mercado usa a quantidade de ações de documentos da CVM "
                                           "fora do acervo do FF3 (DFP 72141; atas IPE 1003825/1019989), entregues antes da data; em 2018-03 "
                                           f"vale também a razão de direitos econômicos de 75. {br(int(b.capitalizacao_quantidade_documental.sum()))} "
                                           "linhas (marca capitalizacao_quantidade_documental); cenário sem_capitalizacao_quantidade_documental."),
        ("Escala do valor de mercado (v15.3)", "O FF3 não tem como saber a escala de um ITR ou DFP anterior ao primeiro FRE da companhia "
                                               "e o lia em unidades: 11 companhias com a quantidade 1000 vezes abaixo (uma 100 vezes acima), "
                                               "corrigidas na capitalização v15.3 (data/research/ff3_capitalizacao_v15_3_20261027). Outras "
                                               "divergências contra a série de valor de mercado da B3 sem quebra exata ficam listadas no manifesto "
                                               "dela, sem correção, à espera de verificação documental."),
        ("Erros-padrão (v15.3)", f"O t de antes agrupa por empresa. Os retornos de uma mesma data andam juntos: agrupando por data e "
                                 f"pelos dois (Cameron, Gelbach e Miller), {br(clu['significativos_5pc']['companhia_e_data'])} de "
                                 f"{br(clu['coeficientes'])} coeficientes dos modelos em painel são significativos a 5%, contra "
                                 f"{br(clu['significativos_5pc']['companhia'])} com o agrupamento por empresa; "
                                 f"{br(clu['deixam_de_ser_com_o_duplo'])} deixam de ser. Desde a v15.5 o t duplo é o principal, com p pela t de Student (colunas "
                                 "t_duplo e p_duplo_t de dentro_da_amostra.csv; aba Critérios)."),
        ("R² (v15.5)", "O R² do MQO com efeito de data é quase todo das dummies de data: no conjunto mercado, desde 2012, "
                       f"{br(float(principal[(principal.conjunto == 'mercado') & (principal.modelo == 'mqo_efeito_data')].r2_incremental.iloc[0]) * 100, 2)} "
                       "ponto percentual vem das regressoras (r2_incremental). Nos efeitos fixos, o R² é o within. Relate o incremental, não o total."),
        ("Sobrevivência (v15.5)", "Na amostra principal não há retorno de deslistagem: as janelas com retorno suspenso, sem instrumento ou sem "
                                  "ponta observada saem (filtros_perdas.csv; os cenários de −30% e −100% da linha Deslistagem medem o efeito). Empresas "
                                  "que deixam a bolsa por dificuldade tendem a ter ROA e FCO baixos, o que atenua os coeficientes (viés de "
                                  "sobrevivência, à maneira de Shumway, 1997): declare no texto."),
        ("Conjunto mercado", "É uma subamostra mais saudável: as linhas do ampliado fora dele (PL ≤ 0, sem beta ou sem momento) têm ROA "
                             "mediano negativo e retorno médio menor. Comparar coeficientes entre ampliado e mercado mistura modelo e amostra; "
                             "use a variante mesmas_linhas_mercado para isso."),
        ("PL negativo e efeitos fixos", "As linhas com PL negativo dominam a variância de PL/ativo e de dívida/ativo (caudas além de ±100% mesmo "
                                        "winsorizadas). ln do ativo e ln do valor de mercado variam pouco dentro da empresa: nos efeitos fixos, "
                                        "esses coeficientes captam reversão à média e ficam mal identificados."),
        ("Cobertura de 2011", f"Só {br(int((pd.to_datetime(b.formation_date).dt.year == 2011).sum()))} formações de 2011 na principal (a "
                              "primeira formação possível é de 30/06/2011 e 2011 não forma ativo médio do ano anterior); 2012 tem "
                              f"{br(int((pd.to_datetime(b.formation_date).dt.year == 2012).sum()))}. Período principal: desde "
                              "2012 (cenário sem_formacoes_2011, amostra desde_2012), com a base completa preservada."),
        ("Calendário do Gretl (v15.2)", "time_id é o trimestre civil (2011T2 = 8045). 2011T4 (8047) não tem observação: abrir_no_gretl.inp "
                                        f"acrescenta calendario_gretl.csv antes de setobs, e o painel fica com {dates_n} períodos; defasagens e "
                                        "diferenças respeitam a distância civil e as posições vazias ficam NA, nunca zero. Conferido no "
                                        "Gretl (gretl_v17.json). O script termina com a amostra principal ativa."),
        ("Pendências (v15)", "Ficam fora, com a causa documentada: os eventos não registrados na série B3, as pontas sem negócio além da "
                             "rolagem de 3 pregões (definição do retorno), casos com reapresentação sem ponte ou escopo misto, os casos "
                             "pendentes da curadoria (data/audits/v15_20261024/c2/casos_pendentes.json) e as janelas com saída depois do "
                             "fim do NEFIN (LEIA_ME da base v17)."),
        ("Robustez (v12.3 a v16)", "Tabelas de robustez em data/audits/estimacao_v17_20261030/v17/grade: winsorização 2,5%/97,5%, sem papéis abaixo de R$ 1, "
                             "mesmas linhas do conjunto mercado para o básico e o ampliado, B/M com patrimônio negativo, convenção do FF3 e limiares de 3 e 10 pp "
                             "da reconstrução pela B3 (colunas winsorizacao e variante)."),
        ("Históricos curtos", f"Na v14 não há regra de maturação na principal (a da v13 exigia 4 formações anteriores elegíveis): "
                              f"{br(int((b.groupby('company_id').size() < 20).sum()))} companhias têm menos de 20 linhas e "
                              f"{br(int((b.groupby('company_id').size() < 8).sum()))} menos de 8 ({br(few['menos_de_8']['linhas'])} linhas; "
                              f"{br(few['menos_de_8']['por_classe'].get('listagem_curta_no_periodo', 0))} por listagem curta no período e "
                              f"{br(few['menos_de_8']['por_classe'].get('listada_com_exclusoes', 0))} listadas por mais tempo, com exclusões; "
                              f"companhias_poucas_observacoes_v15_2.csv, a classificação da v15.2; a {rumo_name}, nova na v16, é de listagem "
                              "curta no período). Poucas linhas finais não é o mesmo que listagem curta: nenhuma "
                              "exclusão nova. O mínimo ex post é só sensibilidade descritiva; na previsão "
                              "o mínimo é contado com o histórico conhecido em cada data (prior_eligible_formations e o treino conhecido)."),
        ("Retornos ajustados", f"Os fatores do NEFIN terminam em {nefin_end}: {br(no_adjusted_after)} janelas com saída posterior "
                               f"(formação {', '.join(dbr(d) for d in no_adjusted_dates)}) ficam sem retorno ajustado; ao todo "
                               f"{br(int(no_adjusted.sum()))} linhas sem CAPM e FF3." if nefin_end else "Fim do NEFIN não encontrado no dicionário."),
        ("Sinais de mercado", "Valor de mercado documental (ações em circulação do documento disponível na data) e beta de 24 a 60 meses; linhas sem "
                              f"histórico ficam fora do conjunto mercado ({br(n - len(market))} linhas)."),
        ("Ponte do FCO (v17)", f"O valor substituído só usa documentos conhecidos na formação, mas a escolha das {br(int(level_n.get(1, 0)))} demonstrações usou o reapresentado, informação posterior: é validação "
                               "curada, não regra mecânica, e assim deve ser declarada no texto. As 20 divergências que são falso positivo ficam como estão, sem marca, e as 3 da AGRO3 sem explicação."),
        ("Soma aceita com rotas divergentes (v17)", f"A soma aceita fica no TTM mesmo com rotas divergentes (B5 encerrada, decisão do pesquisador). {br(ttm_rows)} linhas têm a marca ttm_rotas_divergentes, "
                                                    "contada por demonstração sobre as variáveis TTM da revisão; parte das células é de ebit_ttm e do lucro dos controladores, que não entram em regressora."),
        ("Capitalização não examinada (v17)", "A curadoria de quantidade de ações não leu todas as linhas: 194 da triagem acima de 2× e as excursões listadas em curadoria/capitalizacao/LEIA_ME.md seguem sem conferência "
                                              "documental. O gerador do FF3 fica fora deste repositório: os três defeitos de lógica achados foram corrigidos por entradas, não no leitor."),
        ("Sucessões (v17)", f"5 pares ligados pelos sinais e pela liquidez ({br(succ_rows)} linhas com a marca sucessao_v17). Das classes da antecessora, entra a de maior liquidez no fim (TIET11, CESP6); "
                            "o momento só volta na TIMS3: os demais precisariam de ponte de preço pela relação de troca, código que não existe."),
        ("Janelas e rótulos (v17)", "Janelas do E10 suspensas por coerência (KLBN4, ENEV3, PRIO3) e GPA 31/12/2020 mantido em +42,52%; a alternativa de +39,27% (ASAI3 de 01/03/2021) é o cenário gpa_20201231_asai3_mar21. "
                                    "Os rótulos de janela continuam os da v12.1 (curadoria/retornos/rotulos_reaplicar.csv)."),
        ("Universo", "Amplo para não financeiras negociadas, mas condicionado ao universo documentado e aos critérios; não é um censo da B3."),
        ("Resultados", "Descritivos, sem custos de transação; a família declarada tem Holm e Benjamini-Hochberg (docs/pesquisa/ESPECIFICACAO_V17.md). Não constituem estratégia de investimento."),
        ("Qualidade (v11.4)", f"Marcas por linha sem exclusão: papéis de centavos ({br(q['preco_abaixo_1'])}), volume baixo ({br(q['volume_baixo'])}), "
                              f"PL negativo ({br(q['patrimonio_negativo'])}), salto do ativo sem evento ({br(q['salto_ativo'])}), entrega atrasada "
                              f"({br(q['entrega_atrasada'])}), receita negativa ({br(q['receita_negativa'])}) e primeira versão ausente "
                              f"({br(q['primeira_versao_ausente'])}). Cada uma tem cenário próprio; nenhuma muda a principal."),
        ("Fonte única do retorno", f"{br(sources['fonte_unica_pct'], 1)}% dos retornos têm uma fonte só (Yahoo ou B3); a conferência com uma terceira fonte "
                                   "não faz parte das saídas da v12."),
        ("Deslistagem", "As janelas do fim da negociação sem preço ficam fora da principal; os cenários de -30% e -100% medem o efeito (linhas adicionais)."),
        ("Azul 30/09/2025", fixed["incluir_azul_20250930"]["note"] + "; só no cenário incluir_azul_20250930." if "incluir_azul_20250930" in fixed else ""),
    ]
    ws = wb.create_sheet("Limitações")
    r = title(ws, "Limitações e como tratá-las", "Declaradas na documentação da base; cada uma tem marca, cenário ou nota")
    write_table(ws, pd.DataFrame(limitations, columns=["Tema", "Limitação e tratamento"]), r, widths={"Tema": 26, "Limitação e tratamento": 110},
                wrap_cols=("Limitação e tratamento",))

    for sheet in wb.worksheets:
        sheet.sheet_properties.tabColor = NAVY if sheet.title in ("Apresentação", "Base") else MID
        sheet.page_setup.orientation = "landscape"
        if sheet.title != "Base":
            sheet.page_setup.fitToWidth = 1
            sheet.page_setup.fitToHeight = 0
            sheet.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(OUT)

    # check: the Base sheet has the same rows, keys and values as base_principal
    back = pd.read_excel(OUT, sheet_name="Base", header=1)
    k_back = set(zip(back.company_id, pd.to_datetime(back.formation_date)))
    k_base = set(zip(b.company_id, pd.to_datetime(b.formation_date).dt.tz_localize(None)))
    if len(back) != n or k_back != k_base:
        raise ValueError(f"aba Base difere da base_principal nas chaves: {len(back)} linhas; só na aba {sorted(k_back - k_base)[:3]}; só na base {sorted(k_base - k_back)[:3]}")
    merged = back.merge(b.assign(formation_date=pd.to_datetime(b.formation_date).dt.tz_localize(None)), on=["company_id", "formation_date"], suffixes=("", "_b"))
    numeric = [v for v, _, f in BASE_COLUMNS if f in ("0.00", "0.000") and v in merged]
    worst = max(float((merged[v] - merged[v + "_b"]).abs().max()) if (v + "_b") in merged else 0.0 for v in numeric)
    if worst > 1e-9:
        raise ValueError(f"valor da aba Base difere da base_principal ({worst})")
    nan_gap = [v for v in numeric if (v + "_b") in merged and not merged[v].isna().equals(merged[v + "_b"].isna())]
    flags = [v for v in b.columns if b[v].dtype == bool and v in LABELS]
    flag_gap = [v for v in flags if not merged[v].eq(merged[v + "_b"].map({True: "sim", False: "não"})).all()]
    if nan_gap or flag_gap:
        raise ValueError(f"aba Base difere da base_principal: nulos em {nan_gap}, marcas em {flag_gap}")
    print(json.dumps({"arquivo": str(OUT.relative_to(ROOT)), "linhas_base": len(back), "colunas_base": len(BASE_COLUMNS), "empresas": int(back.company_id.nunique()),
                      "amostra_comum": int((back.complete_ampliado == "sim").sum()), "conjunto_mercado": int((back.complete_mercado == "sim").sum()),
                      "maior_diferenca_numerica": worst, "marcas_conferidas": len(flags),
                      "abas": [s.title for s in load_workbook(OUT, read_only=True).worksheets]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
