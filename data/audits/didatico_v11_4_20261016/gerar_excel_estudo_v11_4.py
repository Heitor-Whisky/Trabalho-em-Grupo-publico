"""Planilha didática da base v11.4 para o leitor do estudo (fundamentos financeiros e retornos futuros trimestrais).

Executar da raiz, depois da preparação v11.4 e da estimação:
    python data/audits/didatico_v11_4_20261016/gerar_excel_estudo_v11_4.py
Só lê as saídas oficiais (data/exports/mestrado_didatico_v11_4_20261016 e data/audits/estimacao_v11_20261004/v11_4*); não muda nada.
Saída: BASE_ESTUDO_MESTRADO_v11_4.xlsx na raiz do projeto. Mesmo desenho da planilha da v11.3, com as marcas de qualidade da v11.4 na
aba Base e no dicionário, os cenários novos e a aba Qualidade (portão de qualidade e conferência dos retornos). Abas:
  Apresentação, Números-chave, Critérios, Dicionário, Base, Descritivas, Correlações, Cenários, Qualidade, Empresas, Resultados, Limitações.
A aba Base traz as colunas usadas no estudo (identificação, datas, retorno, regressoras, amostras e marcas); a base completa, com todas
as colunas de auditoria, continua em base_principal.parquet/.csv e base_gretl.csv. Confere ao fim que a aba Base tem as mesmas linhas,
chaves e valores da base_principal.
"""
import json
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path.cwd()
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016"
EST = ROOT / "data/audits/estimacao_v11_20261004"
OUT = ROOT / "BASE_ESTUDO_MESTRADO_v11_4.xlsx"

NAVY, MID, LIGHT, BAND, GRID, TEXT, MUTED = "1F3864", "2F5597", "D9E1F2", "F3F5F9", "BFC7D5", "222222", "595959"
FONT = "Calibri"
thin = Side(style="thin", color=GRID)
BORDER = Border(bottom=thin)
H_FILL, S_FILL, B_FILL = PatternFill("solid", fgColor=NAVY), PatternFill("solid", fgColor=LIGHT), PatternFill("solid", fgColor=BAND)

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
    ("roa_pct", "ROA (%)", "0.00"), ("roa_pct_winsor", "ROA wins. (%)", "0.00"), ("equity_assets_pct_winsor", "PL/Ativo wins. (%)", "0.00"),
    ("ln_assets", "ln(Ativo)", "0.000"), ("cfo_assets_pct_winsor", "FCO/Ativo wins. (%)", "0.00"),
    ("revenue_growth_pct_winsor", "Cresc. receita wins. (%)", "0.00"), ("debt_assets_pct_winsor", "Dívida/Ativo wins. (%)", "0.00"),
    ("cash_assets_pct_winsor", "Caixa/Ativo wins. (%)", "0.00"), ("asset_turnover_winsor", "Giro do ativo wins.", "0.000"),
    ("complete_basico", "Completa: modelo básico", "@"), ("complete_ampliado", "Completa: modelo ampliado (amostra comum)", "@"),
    ("price_source", "Fonte do preço", "@"), ("janela_com_alerta", "Janela com alerta", "@"), ("quebra_comparabilidade", "Quebra de comparabilidade", "@"),
    ("individual_presumido", "Individual presumido", "@"), ("ttm_trimestres_aceitos", "TTM de trimestres aceitos", "@"),
    ("continuidade_sem_ponte", "Continuidade sem ponte", "@"), ("recovered_company", "Companhia recuperada (round14)", "@"),
    ("new_v11", "Companhia nova v11", "@"), ("new_v11_2", "Companhia nova v11.2 (Smiles)", "@"),
    ("company_rows_main", "Linhas da empresa na principal", "0"), ("company_rows_common", "Linhas da empresa na comum", "0"),
    # v11.4: marcas de qualidade (não excluem; cada uma tem o seu cenário) e o macrossetor do FCA vigente na data
    ("preco_abaixo_1", "Preço de entrada < R$ 1", "@"), ("volume_baixo", "Volume médio < R$ 100 mil", "@"),
    ("patrimonio_negativo", "Patrimônio líquido negativo", "@"), ("salto_ativo", "Salto do ativo sem evento", "@"),
    ("entrega_atrasada", "Entrega atrasada (> 180 dias)", "@"), ("receita_negativa", "Receita TTM negativa", "@"),
    ("primeira_versao_ausente", "Primeira versão ausente", "@"), ("escala_suspeita", "Escala suspeita", "@"),
    ("macrossetor_fca_na_data", "Macrossetor do FCA na data", "@"), ("provento_repetido_estado", "Teste de provento repetido", "@"),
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
    "new_v11": ("Companhia nova na v11 (12 por correção da contagem de DFP, 20 pela safra 2025)", "", "booleano"),
    "new_v11_2": ("Companhia nova na v11.2: a Smiles S.A. original (CVM 023140)", "", "booleano"),
    "company_rows_main": ("Número de linhas da companhia na amostra principal (contagem ex post; só para cenários)", "", "inteiro"),
    "company_rows_common": ("Número de linhas da companhia na amostra comum (contagem ex post; só para cenários)", "", "inteiro"),
}
FLAGS = ["escala_suspeita", "preco_abaixo_1", "volume_baixo", "patrimonio_negativo", "salto_ativo", "entrega_atrasada", "receita_negativa", "primeira_versao_ausente"]
CHECK_LABELS = {"chaves": "Chaves únicas", "datas": "Ordem das datas", "sobreposicao_estrita": "Janelas sem sobreposição estrita",
                "indicadores_recalculados": "Regressoras recalculadas pelos componentes", "limiares": "Presença, cobertura e idade nos limites",
                "valores_finitos": "Retorno e regressoras finitos", "contagens": "Resumo igual à base", "dicionario_gretl": "Dicionário do Gretl completo",
                "dicionario_base": "Dicionário da base completo", "escala_na_base": "Nenhuma linha com escala suspeita na base",
                "fontes_retorno": "Fontes do retorno", "chaves_painel": "Chaves únicas do painel", "escala_suspeita": "Escala suspeita no painel",
                "dicionario_painel": "Dicionário do painel"}
LABELS = {v: l for v, l, _ in BASE_COLUMNS}
OVERRIDE = {"new_v11"}  # the generated dictionary carries a wrong definition for new_v11 (alert text); the Excel uses the right one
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
    "sem_maturacao": "Sem exigir quatro observações anteriores utilizáveis (maturação)",
    "ampliado_obrigatorio": "Crescimento da receita do mesmo documento e exigência das regressoras do ampliado",
    "sem_exigencia_negociacao_nos_extremos": "Sem exigir negociação observada nos dois extremos da janela",
    "idade_maxima_120_dias": "Demonstração com no máximo 120 dias na formação (principal: 200)",
    "referencias_2012_2024": "Só referências contábeis de 2012 a 2024",
    "sem_datas_alem_do_painel": "Sem datas de formação cujo trimestre anterior não está no painel",
    "papel_por_volume_disponivel": "Exige o retorno do papel mais negociado disponível",
    "sem_retornos_b3": "Sem retornos da série de retorno total da B3 (papéis sem série no Yahoo)",
    "com_continuidade_economica_smiles": "Inclui a janela da Smiles S.A. de 30/06/2017, assumindo continuidade econômica na incorporação (v11.3)",
    "maturacao_v8": "Regra de maturação da v8",
    "sem_janelas_com_alerta": "Sem janelas com alerta de fonte, provento ou situação especial",
    "crescimento_sem_base_pequena": "Sem crescimento da receita sobre base pequena do ano anterior",
    "sem_recuperadas": "Sem as companhias recuperadas na round14",
    "sem_quebra_comparabilidade": "Sem indicadores com quebra de comparabilidade por evento societário",
    "sem_novas_v11": "Sem as companhias novas da v11",
    "sem_novas_v11_2": "Sem a Smiles S.A. original (nova na v11.2)",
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
    "sem_escala_suspeita": "Sem linhas com ativo mais de 200 vezes acima ou abaixo da mediana da companhia (v11.4; nenhuma na principal)",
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
}
CRITERIA = [
    ("Universo", "Companhias abertas não financeiras do universo documentado (planilha de referência e rounds 14 a 16), negociadas na B3 de 2011 a 2026."),
    ("Financeiras", "Excluídas (bancos, seguradoras e similares): a estrutura contábil não é comparável aos indicadores do estudo."),
    ("Histórico documental", "Ao menos cinco DFP e cinco anos de ITR com lucro informado. Exercícios parciais contam (ex.: Smiles S.A., DFP 2012 pré-operacional, com receita e lucro zero)."),
    ("Lucro obrigatório", "A linha só entra com lucro líquido TTM observado; prejuízos e zeros são preservados."),
    ("Recuperação judicial", "Companhias em recuperação judicial ficam na amostra (evita viés de sobrevivência)."),
    ("Identidade do emissor", "Cada linha usa demonstrações e ações do mesmo emissor (CNPJ). Papéis de outro emissor não são ligados; a janela que começa depois da extinção do emissor fica fora (Smiles S.A., 30/06/2017)."),
    ("Datas de formação", "Fim de cada trimestre civil, de 31/03/2013 a 30/06/2026 (54 datas), iguais para todas as companhias."),
    ("Informação disponível", "Só demonstrações recebidas pela CVM até a formação (sem informação futura); idade máxima de 200 dias."),
    ("Papel e liquidez", "Uma ação por companhia e data: ON > PN > Unit, com presença de ao menos 95% dos pregões medida nos negócios da B3."),
    ("Retorno", "Retorno de 3 meses da entrada (primeiro pregão após a formação) à saída, com proventos; correções documentadas e verificadas quando o provedor falha."),
    ("Maturação", "A companhia precisa de quatro observações anteriores utilizáveis antes de entrar na principal."),
    ("Winsorização", "Indicadores e retornos winsorizados a 1% e 99% em cada data de formação, só com valores admissíveis; originais preservados."),
    ("Construção e teste", "Construção: formações até 2019; teste fora da amostra: 2020 em diante."),
    ("Mínimo de 20 observações", "Não é critério: é cenário de sensibilidade (contado na principal ou na comum)."),
]
LIMITATIONS = [
    ("Comparabilidade", "A curadoria de eventos societários (fusões, aquisições, cisões) é parcial; marca e cenário sem_quebra_comparabilidade."),
    ("Hipóteses contábeis", "Individual presumido, TTM de trimestres aceitos e continuidade sem ponte são hipóteses declaradas, com marcas e cenários."),
    ("Proventos", "A série B3 reinveste o provento no ex; as reconstruções documentais o somam em caixa. A diferença costuma ser de décimos de ponto."),
    ("Séries curtas", "121 companhias têm menos de 20 linhas; não devem ser apresentadas como séries longas. Nos efeitos fixos pesam pouco."),
    ("Eletropaulo 30/06/2018", "Fora por quebra de ajuste sem retorno validado; a exclusão protege a base."),
    ("Incorporações", "A identidade estrita do emissor é a convenção vigente; a continuidade econômica aparece só como sensibilidade (Smiles)."),
    ("Universo", "Amplo para não financeiras negociadas, mas condicionado ao universo documentado e aos critérios; não é um censo da B3."),
    ("Resultados", "Descritivos, sem ajuste para múltiplos testes nem custos de transação; não constituem estratégia de investimento."),
    ("Qualidade (v11.4)", "Marcas por linha sem exclusão: papéis de centavos (170), volume baixo (511), PL negativo (710), salto do ativo sem evento (42), "
                          "entrega atrasada (48), receita negativa (12) e primeira versão ausente (1.085). Cada uma tem cenário próprio; nenhuma muda a principal."),
    ("Fonte única do retorno", "16,5% dos retornos têm uma fonte só (Yahoo ou B3); quase todos batem, em até 1 pp, com o retorno diário do projeto Fama 3 "
                               "Fatores (terceira fonte; aba Qualidade)."),
    ("Deslistagem", "As janelas do fim da negociação sem preço ficam fora da principal; os cenários de -30% e -100% medem o efeito (linhas adicionais)."),
]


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


def write_table(ws, df, start_row, formats=None, widths=None, band=True, wrap_cols=()):
    formats = formats or {}
    for j, c in enumerate(df.columns, 1):
        ws.cell(row=start_row, column=j, value=c)
    style_header(ws, start_row, len(df.columns))
    for i, row in enumerate(df.itertuples(index=False), start_row + 1):
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and pd.isna(v):
                v = None
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = Font(name=FONT, size=10, color=TEXT)
            cell.border = BORDER
            col = df.columns[j - 1]
            if col in formats:
                cell.number_format = formats[col]
            cell.alignment = Alignment(wrap_text=col in wrap_cols, vertical="top")
            if band and (i - start_row) % 2 == 0:
                cell.fill = B_FILL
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


def main():
    b = pd.read_parquet(BASE / "base_principal.parquet")
    summary = json.loads((BASE / "summary.json").read_text("utf8"))
    dictionary = pd.read_csv(BASE / "dicionario.csv")
    sens = pd.read_csv(BASE / "sensibilidade.csv")
    filters = pd.read_csv(BASE / "filtros_perdas.csv")
    desc = pd.read_csv(BASE / "descritivas.csv")
    corr = pd.read_csv(BASE / "correlacoes.csv")
    vif = pd.read_csv(BASE / "colinearidade.csv")
    macro = pd.read_csv(BASE / "composicao_macrossetor.csv")
    sector = pd.read_csv(BASE / "composicao_setorial.csv")
    firms = pd.read_csv(BASE / "por_empresa.csv")
    inside = pd.read_csv(EST / "v11_4/dentro_da_amostra.csv")
    outside = pd.read_csv(EST / "v11_4/fora_da_amostra.csv")
    same = pd.read_csv(EST / "v11_4_mesma_amostra/comparacao_mesma_amostra.csv")
    gate = json.loads((BASE / "qualidade/qualidade.json").read_text("utf8"))
    # the third source of the returns (Fama-French project) is checked in the gate record, outside the delivery's own inputs
    record = ROOT / "data/audits/qualidade_20261016/saida_v11_4/qualidade.json"
    third = next((c.get("terceira_fonte_ff3") for c in json.loads(record.read_text("utf8"))["checagens"]["base"] if c["checagem"] == "fontes_retorno"), None) if record.exists() else None
    extra = pd.read_csv(BASE / "cenarios_linhas_adicionais.csv")
    missing = [v for v, _, _ in BASE_COLUMNS if v not in b.columns]
    if missing:
        raise ValueError(f"colunas ausentes na base: {missing}")

    wb = Workbook()
    n, firms_n = len(b), b.company_id.nunique()
    common = b[b.complete_ampliado]
    # 1. Apresentação
    ws = wb.active
    ws.title = "Apresentação"
    r = title(ws, "Base do estudo: fundamentos financeiros e retornos futuros trimestrais",
              "Base didática v11.4 · 16/10/2026 · mesmas linhas da v11.3, com marcas de qualidade · painel contábil e formação v11.2")
    r = section(ws, r, "O que é")
    r = para(ws, r, "Painel de companhias abertas não financeiras brasileiras em 54 datas trimestrais (03/2013 a 06/2026). Cada linha é uma empresa numa data de "
                    "formação: os indicadores contábeis conhecidos naquela data (ROA, PL/ativo, tamanho, FCO/ativo, crescimento da receita, dívida/ativo) e o "
                    "retorno da ação nos três meses seguintes. A pergunta do estudo é se os fundamentos ajudam a explicar ou prever esses retornos.", ncols=2, height=48)
    r = para(ws, r, "Nenhuma informação futura entra nos indicadores: só demonstrações recebidas pela CVM até a formação. O retorno começa no primeiro pregão "
                    "depois da formação.", ncols=2, height=32)
    r += 1
    r = section(ws, r, "Números principais")
    key = pd.DataFrame([
        ("Observações (empresa × data) na amostra principal", n), ("Empresas na amostra principal", firms_n),
        ("Observações na amostra comum (modelos básico e ampliado)", len(common)), ("Empresas na amostra comum", common.company_id.nunique()),
        ("Datas de formação", b.formation_date.nunique()), ("Observações de construção (até 2019)", int((b.split == "construction").sum())),
        ("Observações de teste (2020 em diante)", int((b.split == "test").sum())),
    ], columns=["Indicador", "Valor"])
    r = write_table(ws, key, r, formats={"Valor": "#,##0"}, widths={"Indicador": 58, "Valor": 14})
    r = section(ws, r, "Abas desta planilha")
    guide = pd.DataFrame([
        ("Números-chave", "Contagens por ano, período, macrossetor e setor"), ("Critérios", "Regras de inclusão e o funil de exclusões, etapa por etapa"),
        ("Dicionário", "Definição, fórmula, unidade e limitação de cada coluna da aba Base; nome no Gretl"),
        ("Base", "As observações da amostra principal com as colunas do estudo (filtros ativados)"),
        ("Descritivas", "Estatísticas das variáveis winsorizadas e fatores de inflação da variância"), ("Correlações", "Correlações entre as variáveis do estudo"),
        ("Cenários", "Sensibilidades: o que muda em cada uma e quantas observações restam"),
        ("Qualidade", "Portão de qualidade da entrega, marcas por linha e conferência do retorno com uma terceira fonte"),
        ("Empresas", "Cobertura de cada empresa na amostra"),
        ("Resultados", "Coeficientes dentro da amostra, desempenho fora da amostra e comparação básico × ampliado"),
        ("Limitações", "O que a base não resolve e como tratar no texto"),
    ], columns=["Aba", "Conteúdo"])
    r = write_table(ws, guide, r, widths={"Aba": 58, "Conteúdo": 14}, wrap_cols=("Conteúdo",))
    ws.column_dimensions["B"].width = 80
    r = section(ws, r, "Arquivos de origem")
    r = para(ws, r, "data/exports/mestrado_didatico_v11_4_20261016: base_principal.parquet/.csv (todas as colunas), base_gretl.csv e abrir_no_gretl.inp (Gretl), "
                    "sensibilidade.csv, cenarios_linhas_adicionais.csv, qualidade/qualidade.json, LEIA_ME_BASE_DIDATICA_V11_4.md. Esta planilha é gerada por "
                    "data/audits/didatico_v11_4_20261016/gerar_excel_estudo_v11_4.py.", ncols=2, height=32)

    # 2. Números-chave
    ws = wb.create_sheet("Números-chave")
    r = title(ws, "Números-chave da amostra", "Contagens da amostra principal; a amostra comum é a das linhas completas no modelo ampliado")
    year = b.assign(ano=pd.to_datetime(b.formation_date).dt.year).groupby("ano").agg(
        observacoes=("company_id", "size"), empresas=("company_id", "nunique"), comum=("complete_ampliado", "sum")).reset_index()
    year.columns = ["Ano da formação", "Observações", "Empresas", "Na amostra comum"]
    r = section(ws, r, "Por ano da data de formação")
    r = write_table(ws, year, r, formats={c: "#,##0" for c in year.columns[1:]}, widths={"Ano da formação": 18, "Observações": 14, "Empresas": 14, "Na amostra comum": 18})
    per = b.groupby("split").agg(observacoes=("company_id", "size"), empresas=("company_id", "nunique")).reset_index()
    per["split"] = per.split.map({"construction": "Construção (até 2019)", "test": "Teste (2020 em diante)"})
    per.columns = ["Período", "Observações", "Empresas"]
    r = section(ws, r, "Por período")
    r = write_table(ws, per, r, formats={"Observações": "#,##0", "Empresas": "#,##0"})
    macro = macro.rename(columns={"macro_sector": "Macrossetor", "companies": "Empresas", "observations": "Observações", "sectors": "Setores"})
    r = section(ws, r, "Por macrossetor")
    r = write_table(ws, macro, r, formats={"Empresas": "#,##0", "Observações": "#,##0"}, widths={"Macrossetor": 34})
    sec = sector[["sector", "original_companies", "selected_companies", "selected_observations"]].fillna(0).sort_values("selected_observations", ascending=False)
    sec.columns = ["Setor (CVM)", "Empresas no universo", "Empresas na amostra", "Observações na amostra"]
    r = section(ws, r, "Por setor")
    write_table(ws, sec, r, formats={c: "#,##0" for c in sec.columns[1:]}, widths={"Setor (CVM)": 46})
    ws.column_dimensions["A"].width = 46

    # 3. Critérios
    ws = wb.create_sheet("Critérios")
    r = title(ws, "Critérios de inclusão e exclusão", "Regras aplicadas a todas as empresas; nenhuma foi escolhida pelo resultado econométrico")
    r = section(ws, r, "Regras")
    r = write_table(ws, pd.DataFrame(CRITERIA, columns=["Critério", "Regra"]), r, widths={"Critério": 26, "Regra": 110}, wrap_cols=("Regra",))
    r = section(ws, r, "Funil de exclusões (posições empresa × data da formação)")
    r = para(ws, r, f"Ponto de partida: {int(filters.remaining.iloc[0] + filters.removed.iloc[0]):,} posições empresa × data das companhias do universo "
                    "com demonstração. Cada linha retira as posições pelo primeiro motivo que se aplica; a última coluna mostra quantas empresas restam.".replace(",", "."), ncols=6, height=32)
    funnel = filters.assign(etapa=filters.step.map(FILTER_LABELS).fillna(filters.step))[["etapa", "explanation", "removed", "remaining", "companies"]]
    funnel.columns = ["Etapa", "O que retira", "Retiradas", "Restantes", "Empresas restantes"]
    write_table(ws, funnel, r, formats={"Retiradas": "#,##0", "Restantes": "#,##0", "Empresas restantes": "#,##0"},
                widths={"Etapa": 26, "O que retira": 110, "Retiradas": 12, "Restantes": 12, "Empresas restantes": 18}, wrap_cols=("Etapa", "O que retira"))

    # 4. Dicionário
    ws = wb.create_sheet("Dicionário")
    r = title(ws, "Dicionário das variáveis", "Colunas da aba Base; 'wins.' = winsorizada a 1% e 99% por data de formação")
    dmap = dictionary.set_index("variable")
    rows = []
    for v, label, _ in BASE_COLUMNS:
        if v in dmap.index and v not in OVERRIDE:
            d = dmap.loc[v]
            definition, unit = d.get("definition"), d.get("unit")
            original = v[: -len("_winsor")] if v.endswith("_winsor") else None
            if original in dmap.index:  # the winsorized copy keeps the meaning and the unit of the original (the generated dictionary labels them all in pp)
                definition = f"{dmap.loc[original, 'definition']}; versão winsorizada a 1% e 99% em cada data de formação"
                unit = dmap.loc[original, "unit"]
            rows.append((label, v, d.get("gretl_name"), definition, d.get("formula"), unit, d.get("limitation")))
        else:
            definition, formula, unit = EXTRA_DEFINITIONS.get(v, ("", "", ""))
            rows.append((label, v, dmap.loc[v, "gretl_name"] if v in dmap.index else None, definition, formula, unit, dmap.loc[v, "limitation"] if v in dmap.index else None))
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
    r = title(ws, "Estatísticas descritivas", "Variáveis winsorizadas da amostra principal (pontos percentuais, exceto ln do ativo e giro)")
    names = {"return_future_pct_winsor": "Retorno 3 meses wins. (%)", "roa_pct_winsor": "ROA wins. (%)", "equity_assets_pct_winsor": "PL/Ativo wins. (%)",
             "ln_assets": "ln(Ativo)", "cfo_assets_pct_winsor": "FCO/Ativo wins. (%)", "revenue_growth_pct_winsor": "Cresc. receita wins. (%)",
             "debt_assets_pct_winsor": "Dívida/Ativo wins. (%)", "cash_assets_pct_winsor": "Caixa/Ativo wins. (%)", "asset_turnover_winsor": "Giro do ativo wins."}
    dd = desc.assign(variable=desc.variable.map(names).fillna(desc.variable)).rename(columns={
        "variable": "Variável", "count": "N", "mean": "Média", "std": "Desvio-padrão", "min": "Mínimo", "50%": "Mediana", "max": "Máximo"})
    r = write_table(ws, dd, r, formats={**{c: "0.00" for c in dd.columns[2:]}, "N": "#,##0"}, widths={"Variável": 28})
    r = section(ws, r, "Colinearidade (fator de inflação da variância)")
    vv = vif.assign(variable=vif.variable.map(names).fillna(vif.variable),
                    transformation=vif.transformation.map({"levels": "níveis", "demeaned_company": "desvios da média da empresa"}).fillna(vif.transformation)).rename(columns={"variable": "Variável", "transformation": "Transformação", "vif": "VIF", "n": "N"})
    r = write_table(ws, vv, r, formats={"VIF": "0.00", "N": "#,##0"}, widths={"Variável": 28, "Transformação": 16})
    para(ws, r, "VIF abaixo de 5 indica colinearidade baixa entre as regressoras.", ncols=6)

    # 7. Correlações
    ws = wb.create_sheet("Correlações")
    r = title(ws, "Correlações de Pearson", "Variáveis winsorizadas, amostra principal")
    cc = corr.copy()
    cc["variable"] = cc.variable.map(names).fillna(cc.variable)
    cc.columns = ["Variável"] + [names.get(c, c) for c in corr.columns[1:]]
    end = write_table(ws, cc, r, formats={c: "0.00" for c in cc.columns[1:]}, widths={c: 16 for c in cc.columns}, band=False)
    ws.column_dimensions["A"].width = 28
    rng = f"B{r + 1}:{get_column_letter(len(cc.columns))}{r + len(cc)}"
    ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=-1, start_color="C55A11", mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                       end_type="num", end_value=1, end_color="2F5597"))
    para(ws, end, "Azul: correlação positiva; laranja: negativa. A correlação do retorno com os indicadores é próxima de zero, o esperado para retornos de curto prazo.", ncols=8)

    # 8. Cenários
    ws = wb.create_sheet("Cenários")
    r = title(ws, "Cenários de sensibilidade", "Cada cenário refaz a preparação inteira (filtros e maturação) com uma regra alterada")
    main_n = int(sens.loc[sens.scenario == "main", "observations"].iloc[0])
    sc = sens.assign(desc=sens.scenario.map(SCENARIOS).fillna(""), diff=sens.observations - main_n,
                     media=sens.get("mean_return_pct"))[["scenario", "desc", "observations", "companies", "diff", "media"]]
    sc.columns = ["Cenário", "O que muda", "Observações", "Empresas", "Diferença para a principal", "Retorno médio com as linhas adicionais (%)"]
    r = write_table(ws, sc, r, formats={"Observações": "#,##0", "Empresas": "#,##0", "Diferença para a principal": "+#,##0;-#,##0;0",
                                        "Retorno médio com as linhas adicionais (%)": "0.00"},
                    widths={"Cenário": 36, "O que muda": 80, "Observações": 13, "Empresas": 11, "Diferença para a principal": 16,
                            "Retorno médio com as linhas adicionais (%)": 18}, wrap_cols=("O que muda",))
    para(ws, r, "Os filtros diretos do Gretl (smpl ... --restrict) só retiram linhas marcadas e não refazem a maturação; para reproduzir um cenário use estes números "
                "(sensibilidade.csv). O mínimo de 20 é contado na amostra principal ou dentro da comum.", ncols=5, height=32)

    # 8b. Qualidade (v11.4)
    ws = wb.create_sheet("Qualidade")
    r = title(ws, "Qualidade dos dados", f"Portão de qualidade da entrega: {gate['situacao']} · marcas por linha, sem exclusão da amostra principal")
    r = section(ws, r, "Checagens automáticas (marketdata quality-gate)")
    rows = [(group, CHECK_LABELS.get(c["checagem"], c["checagem"]), c["situacao"], c["descricao"]) for group, checks in gate["checagens"].items() for c in checks]
    qg = pd.DataFrame(rows, columns=["Entrega", "Checagem", "Situação", "O que confere"])
    qg["Entrega"] = qg.Entrega.map({"base": "base", "painel": "painel v11.2"})
    r = write_table(ws, qg, r, widths={"Entrega": 14, "Checagem": 40, "Situação": 10, "O que confere": 100}, wrap_cols=("O que confere",))
    r = para(ws, r, "ok: a regra vale; alerta: para leitura (não bloqueia); falha: a entrega não seria publicada. Os alertas do painel (escala, identidade "
                    "contábil, dicionário) descrevem o painel inteiro; a base não tem nenhuma linha com escala suspeita.", ncols=4, height=32)
    r = section(ws, r, "Marcas de qualidade na amostra principal")
    marks = pd.DataFrame([(LABELS[f], f, int(b[f].sum()), int(b.loc[b[f], "company_id"].nunique()),
                           int(sens.loc[sens.scenario == "sem_" + f, "observations"].iloc[0]) if (sens.scenario == "sem_" + f).any() else None) for f in FLAGS],
                         columns=["Marca", "Coluna", "Linhas", "Empresas", "Observações no cenário sem a marca"])
    r = write_table(ws, marks, r, formats={"Linhas": "#,##0", "Empresas": "#,##0", "Observações no cenário sem a marca": "#,##0"},
                    widths={"Marca": 40, "Coluna": 26, "Linhas": 10, "Empresas": 10, "Observações no cenário sem a marca": 22})
    sources = next(c for c in gate["checagens"]["base"] if c["checagem"] == "fontes_retorno")
    r = section(ws, r, "Fontes do retorno")
    src = pd.DataFrame(list(sources["por_resultado"].items()), columns=["Conferência Yahoo × B3", "Linhas"])
    r = write_table(ws, src, r, formats={"Linhas": "#,##0"}, widths={"Conferência Yahoo × B3": 40, "Linhas": 10})
    if third:
        thousands = lambda x: f"{x:,}".replace(",", ".")
        r = para(ws, r, f"Terceira fonte (retorno diário ajustado do projeto Fama 3 Fatores, composto na mesma janela): {thousands(third['janelas_comparaveis'])} janelas "
                        f"comparáveis, {str(third['confirmadas_1pp_pct']).replace('.', ',')}% dentro de 1 pp. Das {thousands(third['fonte_unica_comparaveis'])} janelas com uma "
                        f"fonte só que o FF3 cobre, {thousands(third['fonte_unica_confirmadas_1pp'])} batem em até 1 pp (registro em data/audits/qualidade_20261016).", ncols=4, height=32)
    r = section(ws, r, "Cenários com linhas adicionais")
    added = extra.groupby("scenario", sort=False).agg(linhas=("company_id", "size"), empresas=("company_id", "nunique"), retorno=("return_future_pct", "mean")).reset_index()
    added["scenario"] = added.scenario.map(SCENARIOS).fillna(added.scenario)
    added.columns = ["Cenário", "Linhas adicionadas", "Empresas", "Retorno médio das linhas adicionadas (%)"]
    write_table(ws, added, r, formats={"Linhas adicionadas": "#,##0", "Empresas": "#,##0", "Retorno médio das linhas adicionadas (%)": "0.00"},
                widths={"Cenário": 80, "Linhas adicionadas": 12, "Empresas": 10, "Retorno médio das linhas adicionadas (%)": 20}, wrap_cols=("Cenário",))

    # 9. Empresas
    ws = wb.create_sheet("Empresas")
    r = title(ws, "Cobertura por empresa", "Observações de cada empresa na amostra principal")
    info = b.sort_values("formation_date").groupby("company_id").agg(ticker=("ticker", "last"), sector=("sector", "last"), macro=("macro_sector", "last"),
                                                                      comum=("complete_ampliado", "sum"),
                                                                      primeira=("formation_date", "min"), ultima=("formation_date", "max")).reset_index()
    ff = firms[["company_id", "name", "observations"]].merge(info, on="company_id", how="left").sort_values("name")
    ff["primeira"] = pd.to_datetime(ff.primeira).dt.tz_localize(None)
    ff["ultima"] = pd.to_datetime(ff.ultima).dt.tz_localize(None)
    ff = ff[["name", "company_id", "ticker", "sector", "macro", "observations", "comum", "primeira", "ultima"]]
    ff.columns = ["Empresa", "Código interno", "Ticker (última data)", "Setor (CVM)", "Macrossetor", "Observações", "Na amostra comum",
                  "Primeira formação", "Última formação"]
    write_table(ws, ff, r, formats={"Observações": "#,##0", "Na amostra comum": "#,##0", "Primeira formação": "dd/mm/yyyy", "Última formação": "dd/mm/yyyy"},
                widths={"Empresa": 40, "Código interno": 15, "Ticker (última data)": 12, "Setor (CVM)": 36, "Macrossetor": 26, "Observações": 12,
                        "Na amostra comum": 14, "Primeira formação": 14, "Última formação": 14})
    ws.freeze_panes = f"B{r + 1}"
    ws.auto_filter.ref = f"A{r}:I{r + len(ff)}"

    # 10. Resultados
    ws = wb.create_sheet("Resultados")
    r = title(ws, "Resultados da estimação (descritivos)", "Retorno de 3 meses winsorizado; amostra completa; erros-padrão agrupados por empresa (Fama-MacBeth: Newey-West)")
    models = {"mqo_efeito_data": "MQO com efeito de data", "efeitos_fixos_companhia_data": "Efeitos fixos de empresa e data", "fama_macbeth": "Fama-MacBeth"}
    for conj, label in (("basico", "Modelo básico"), ("ampliado", "Modelo ampliado")):
        x = inside[(inside.amostra == "completa") & (inside.dependente == "retorno") & (inside.conjunto == conj)]
        x = x.assign(modelo=x.modelo.map(models), variavel=x.variavel.map(names).fillna(x.variavel))[["modelo", "variavel", "coef", "ep", "t", "p", "n", "companhias"]]
        x.columns = ["Modelo", "Variável", "Coeficiente", "Erro-padrão", "t", "p-valor", "N", "Empresas"]
        r = section(ws, r, f"Dentro da amostra: {label.lower()}")
        r = write_table(ws, x, r, formats={"Coeficiente": "0.000", "Erro-padrão": "0.000", "t": "0.00", "p-valor": "0.000", "N": "#,##0", "Empresas": "#,##0"},
                        widths={"Modelo": 32, "Variável": 26})
    oos = {"mqo_agrupado": "MQO agrupado", "efeitos_fixos": "Efeitos fixos", "fama_macbeth": "Fama-MacBeth"}
    y = outside[(outside.amostra == "completa") & (outside.dependente == "retorno")]
    y = y.assign(modelo=y.modelo.map(oos), conjunto=y.conjunto.map({"basico": "básico", "ampliado": "ampliado"}), r2=y.r2_fora * 100)[
        ["conjunto", "modelo", "minimo_treino", "r2", "acerto_sinal", "n", "companhias"]]
    y.columns = ["Conjunto", "Modelo", "Mínimo de linhas", "R² fora da amostra (%)", "Acerto do sinal", "Previsões", "Empresas"]
    r = section(ws, r, "Fora da amostra (janela expansiva, teste de 2020 em diante; referência: média histórica)")
    r = write_table(ws, y, r, formats={"R² fora da amostra (%)": "0.00", "Acerto do sinal": "0.0%", "Previsões": "#,##0", "Empresas": "#,##0"},
                    widths={"Conjunto": 32, "Modelo": 26})
    z = same[(same.amostra == "completa") & (same.dependente == "retorno")]
    z = z.assign(modelo=z.modelo.map(oos), d=z.delta_r2 * 100,
                 aplicacao_minimo=z.aplicacao_minimo.map({"so_teste": "só no teste", "treino_e_teste": "no treino e no teste"}))[["minimo_treino", "aplicacao_minimo", "modelo", "n", "d", "dm_p", "cw_p"]]
    z.columns = ["Mínimo de linhas", "Aplicação do mínimo", "Modelo", "Previsões", "Ganho de R² do ampliado (pp)", "Diebold-Mariano (p)", "Clark-West (p)"]
    r = section(ws, r, "Básico × ampliado nas mesmas observações")
    r = write_table(ws, z, r, formats={"Previsões": "#,##0", "Ganho de R² do ampliado (pp)": "0.00", "Diebold-Mariano (p)": "0.000", "Clark-West (p)": "0.000"},
                    widths={"Mínimo de linhas": 32, "Aplicação do mínimo": 26})
    for col, width in zip("ABCDEFGH", (32, 26, 16, 14, 16, 16, 16, 14)):
        ws.column_dimensions[col].width = width
    r = section(ws, r, "Leitura")
    for text in ["O ROA tem coeficiente positivo e significativo no MQO com efeito de data e no Fama-MacBeth, e perde significância com efeitos fixos de empresa: "
                 "a relação vem sobretudo das diferenças entre empresas, não da variação de cada empresa ao longo do tempo.",
                 "Fora da amostra, nenhum modelo supera a média histórica (R² negativo) e o acerto do sinal fica perto de 50%.",
                 "Nas mesmas observações, o modelo ampliado não mostra ganho preditivo consistente sobre o básico (Diebold-Mariano sem rejeição; sinais isolados "
                 "de Clark-West só em especificações de efeitos fixos para o excesso sobre o Ibovespa, entre 60 comparações).",
                 "Os resultados são descritivos: sem ajuste para múltiplos testes e sem custos de transação."]:
        r = para(ws, r, "• " + text, ncols=8, height=32)

    # 11. Limitações
    ws = wb.create_sheet("Limitações")
    r = title(ws, "Limitações e como tratá-las", "Declaradas na documentação da base; cada uma tem marca, cenário ou nota")
    write_table(ws, pd.DataFrame(LIMITATIONS, columns=["Tema", "Limitação e tratamento"]), r, widths={"Tema": 26, "Limitação e tratamento": 110},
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
    print(json.dumps({"arquivo": str(OUT.relative_to(ROOT)), "linhas_base": len(back), "empresas": int(back.company_id.nunique()),
                      "amostra_comum": int((back.complete_ampliado == "sim").sum()), "maior_diferenca_numerica": worst,
                      "abas": [s.title for s in load_workbook(OUT, read_only=True).worksheets]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
