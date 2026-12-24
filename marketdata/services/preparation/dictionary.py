"""Texts of the dictionary of a delivery: the labels of the exclusion steps and the entries of the columns the preparation adds."""



LABELS = {
 'outside_reference_period':'Referência contábil fora do período configurado',
 'invalid_signal_date':'Data do sinal ausente ou anterior à referência',
 'ambiguous_reference':'Data contábil ambígua identificada na auditoria',
 'repeated_investment_window':'Mesma janela de retorno: mantida referência contábil mais recente',
 'another_signal_in_quarter':'Mais de um sinal no trimestre: mantida divulgação mais recente',
 'stale_statement':'Demonstração ultrapassa a defasagem máxima configurada',
 'liquidity_unavailable_or_below_threshold':'Presença ou cobertura de liquidez insuficiente/desconhecida',
 'instrument_or_return_unavailable':'Instrumento ou retorno tecnicamente indisponível',
 'invalid_prices_or_dates':'Extremos inválidos, datas incompatíveis ou vínculo fora da ocorrência',
 'b3_endpoint_not_observed':'Negócio B3 não observado em pelo menos um extremo',
 'missing_or_invalid_feature':'Regressora ausente ou transformação numericamente inválida',
 'feature_not_known_at_signal':'Regressora sem comprovação de disponibilidade até o sinal',
 'mixed_scope_feature':'Regressora utilizada mistura escopos individual/consolidado',
 'invalid_denominator':'Denominador necessário não positivo ou não finito',
 'invalid_liquidity_timing':'Data final da janela de liquidez ausente ou não anterior ao sinal',
 'inconsistent_feature_components':'Indicador canônico diverge dos componentes da definição configurada',
 'core_internal_gap_in_feature':'Variável configurada em lacuna interna da série (causa mapeada no painel)',
 'endpoint_not_observed':'Negociação não observada no provedor em pelo menos um extremo',
 'insufficient_prior_history':'Companhia ainda sem o mínimo de observações anteriores utilizáveis',
 'benchmark_unavailable':'Retorno do índice de referência indisponível na mesma janela',
 'fora_do_periodo_confiavel_da_companhia':'Data de formação ou janela de retorno fora do período confiável da companhia',
 'return_suspended':'Retorno da janela suspenso na revisão (evento sem ajuste confiável; linha mantida na auditoria)',
}


# v12.4 diagnostic_labels: separate "no listed instrument" from a liquidity window dated wrongly, and say what the endpoint test checks
V12_4_LABELS = {'no_listed_candidate':'Nenhum instrumento listado elegível na data (a linhagem da companhia não tem candidato válido); não é data de liquidez inválida',
                'endpoint_not_observed':'Negociação não observada em pelo menos um extremo, nem no provedor nem na B3 quando a formação usa endpoint_b3_trades'}


V13_LABELS = {'no_provider_price_series':'Instrumento sem série de preços no provedor na data (instrumento indisponível; não é ausência de negócios)',
              'liquidity_history_incomplete':'Janela de liquidez incompleta (histórico do instrumento menor que a janela exigida)',
              'liquidity_below_threshold':'Presença ou cobertura de liquidez abaixo do mínimo, ou desconhecida'}


GRETL_NAMES = {'janela_apos_cancelamento_registro':'janela_apos_cancel','return_known_date':'ret_known_date','previous_window_known_at_formation':'prev_window_known','formation_is_trading_day':'formation_trading_day',
               'recovered_company':'recovered','janela_com_alerta':'window_alert','revenue_growth_months':'growth_months',
               'revenue_growth_comparative_months':'growth_comp_months','revenue_growth_period_irregular':'growth_irregular',
               'revenue_growth_prior_base_assets_pct':'growth_base_assets','revenue_growth_small_base':'growth_small_base',
               'revenue_current_zero':'revenue_zero','same_statement_as_previous_date':'same_statement',
               'quebra_comparabilidade':'comp_break','quebra_comparabilidade_crescimento':'comp_break_growth',
               'quebra_comparabilidade_nivel':'comp_break_level','company_rows_main':'n_firm_main','company_rows_common':'n_firm_common',
               'statement_fallback_used':'stmt_fallback','entry_roll_sessions':'entry_roll','exit_roll_sessions':'exit_roll',
               'escopo_equivalente_b3':'escopo_eq_b3'}


NEW_DICTIONARY = {
 'return_known_date':('Data em que o retorno da janela fica conhecido (saída)','data','Na janela expansiva, a data t só usa linhas com return_known_date ≤ formation_date(t).'),
 'formation_known_date':('Data em que o retorno winsorizado da formação fica conhecido','data','Maior return_known_date entre as linhas da amostra na mesma data de winsorização, as que fixam os limites do alvo; na janela expansiva, o alvo winsorizado só entra com formation_known_date ≤ formation_date(t).'),
 'previous_window_exit_date':('Saída da janela formada na data anterior','data','Primeiro pregão na data de formação ou depois dela.'),
 'previous_window_known_at_formation':('O retorno da janela anterior já é conhecido na data de formação','booleano','Falso quando a formação cai fora de pregão (todo 31/12 e fins de trimestre em fim de semana); nulo na primeira data.'),
 'formation_is_trading_day':('A data de formação é pregão','booleano','Em pregão, o retorno entre o fechamento da formação e o do pregão seguinte fica fora das duas janelas.'),
 'recovered_company':('Companhia recuperada na revisão do universo (round14)','booleano','Sem mapeamentos curados; ver o cenário sem_recuperadas.'),
 'janela_com_alerta':('Janela de retorno com algum alerta de fonte ou de provento','booleano','Alertas da tabela inputs.window_alerts; não exclui linhas (cenário sem_janelas_com_alerta).'),
 'revenue_growth_document':('Documento do qual vem a receita acumulada comparada','texto','Documento componente da linhagem ou, na falta, o da observação.'),
 'revenue_growth_months':('Meses do período acumulado atual no crescimento da receita','meses','Pelos inícios econômicos do documento (3, 6, 9 ou 12 no padrão).'),
 'revenue_growth_comparative_months':('Meses do período comparativo do ano anterior','meses','Pelos inícios e fins econômicos do mesmo documento.'),
 'revenue_growth_expected_months':('Meses esperados pelo ano fiscal da companhia','meses','Ano fiscal pelo mês da DFP mais recente com referência até a da observação (segue mudanças de encerramento); sem DFP anterior, o mês mais frequente das DFP; sem DFP, dezembro.'),
 'revenue_growth_period_irregular':('Período comparado irregular no crescimento da receita','booleano','Meses fora de 3/6/9/12, diferentes entre atual e comparativo ou do esperado pelo ano fiscal vigente na referência. Alerta, não exclui.'),
 'revenue_growth_start_reviewed':('Início do período do crescimento da receita revisto (D10 da revisão da v16.2)','booleano','Início na véspera do exercício contado como o primeiro dia, ou mês da DFP confirmado pelo acumulado do último ITR do mesmo exercício.'),
 'revenue_growth_prior_base_assets_pct':('Receita comparativa do ano anterior, anualizada, sobre o ativo','pontos percentuais','100 × receita comparativa × 12 / meses comparativos / ativo.'),
 'revenue_growth_small_base':('Base do crescimento da receita pequena','booleano','Base anualizada abaixo do corte configurado (padrão 1% do ativo); substitui o alerta sobre a receita TTM. Ver cenário crescimento_sem_base_pequena.'),
 'revenue_current_zero':('Receita acumulada atual igual a zero','booleano','Conferida pela rota da linhagem; zero por ausência vira correção documentada (revenue_growth_correction).'),
 'revenue_growth_correction':('Correção aplicada ao crescimento da receita','texto','receita_atual_zero_por_ausencia: crescimento anulado no painel e na linhagem usada.'),
 'same_statement_as_previous_date':('Mesma demonstração da data de formação anterior','booleano','A companhia não divulgou demonstração nova no trimestre; os indicadores se repetem.'),
 'quebra_comparabilidade':('Quebra de comparabilidade por evento societário (fusão, aquisição de controle, cisão)','booleano','Alerta de inputs.comparability_alerts; não exclui (cenário sem_quebra_comparabilidade).'),
 'quebra_comparabilidade_crescimento':('O crescimento compara períodos de antes e depois de um evento societário','booleano','Marcado enquanto o comparativo acumulado atravessa a data econômica do evento.'),
 'quebra_comparabilidade_nivel':('ROA, giro e FCO sobre ativo misturam a base de antes e depois de um evento societário','booleano','Marcado por quatro documentos a partir do evento (TTM e ativo médio).'),
 'evento_societario':('Evento societário que motiva o alerta de comparabilidade','texto',''),
 'data_evento_economico':('Data econômica do evento societário (fechamento), distinta da troca de ticker na B3','data',''),
 'value_corrections':('Correções documentadas de valor do painel (variável:motivo)','texto','Só NA com motivo e evidência (inputs.value_corrections); nenhum valor é imputado.'),
 'company_rows_main':('Linhas da companhia na amostra principal','contagem','Contada na amostra final inteira: informação ex post, só para os cenários de mínimo de observações.'),
 'company_rows_common':('Linhas da companhia na amostra comum','contagem','Idem, contada na amostra comum.'),
 'statement_fallback_used':('Observação formada com a demonstração anterior (regra de fallback)','booleano','Só nos cenários R1/R2.'),
 'escopo_equivalente_b3':('Alguma regressora soma trimestres de escopos diferentes provados iguais (regra B3 da v15)','booleano','Catálogo inputs.scope_equivalence (equivalencia_escopo_b3.csv): o trimestre individual tem o consolidado igual, ou o TTM misto é igual ao só individual; sem a regra, a linha sairia por mixed_scope_feature.'),
 'entry_roll_sessions':('Pregões que a entrada avançou até o primeiro negócio (rolagem das pontas, B2 da v15)','inteiro','0 quando a entrada está no pregão exato; no máximo 3. Marca da regra, sem mudar o retorno.'),
 'exit_roll_sessions':('Pregões que a saída recuou até o último negócio (rolagem das pontas, B2 da v15)','inteiro','0 quando a saída está no pregão exato; no máximo 3. Com saída recuada, exit_date fica antes de target_date.'),
 'setor_fca_na_data':('Setor de atividade declarado no FCA vigente na data de formação','categoria','Último FCA recebido pela CVM até a data (dados abertos fca_cia_aberta); nulo sem FCA até a data. sector continua o setor do cadastro atual.'),
 'macrossetor_fca_na_data':('Macrossetor do setor do FCA vigente na data de formação','categoria','Mesmo agrupamento de macro_sector (sector_groups), com as holdings de um setor no macrossetor do setor; para efeitos de setor sem informação posterior à data.'),
 'situacao_emissor_fca_na_data':('Situação do emissor declarada no FCA vigente na data de formação','categoria','Último FCA recebido pela CVM até a data (fase operacional, pré-operacional, recuperação judicial ou extrajudicial, falência, liquidação...); nulo sem FCA até a data. Só marca: nenhuma linha sai.'),
 'situacao_registro_fca_na_data':('Situação do registro na CVM declarada no FCA vigente na data de formação','categoria','Mesmo FCA; a tabela de companhias traz a situação de hoje, esta é a da data. Nulo sem FCA até a data.'),
 'nome_fca_na_data':('Nome empresarial no FCA vigente na data de formação','texto','Mesmo FCA; o nome da tabela de companhias é o de hoje em todos os anos. Nulo sem FCA até a data ou sem o campo no arquivo.'),
 'provento_repetido_estado':('Estado do teste de provento repetido da v9 na janela','categoria','nao_se_aplica: retorno fora da série B3 (o teste só vale para ela); sem_repeticao: janela testada na v9 sem repetição; codigo_duplo, inconclusivo, repeticao ou parcelas: classe encontrada; nao_testado: janela da série B3 sem o teste, por ser posterior à v9 ou por ter passado do Yahoo à B3 depois dela.'),
}


# v11.4 (dictionary_complete): rows of the metadata columns of a documented regressor, from the column suffix.
SUFFIX_DICTIONARY = {
 '_available_from':('Data a partir da qual todos os componentes de {v} estão disponíveis','data','Maior data de disponibilidade entre os componentes (metadados da linhagem).'),
 '_known_at_signal':('{v} conhecida na data do sinal (formação)','booleano','Regra feature_knowledge da configuração; falso exclui a linha quando a regressora é obrigatória.'),
 '_cutoff_mark':('{v} conhecida no corte da própria demonstração','booleano','Marca anterior à regra available_by_signal, mantida para comparação.'),
 '_routes':('Rotas de cálculo dos componentes de {v}','texto','Rotas da linhagem separadas por ponto e vírgula.'),
 '_mixed_scope':('{v} mistura escopos individual e consolidado','booleano','Componentes de escopos diferentes; ver exclude_mixed_scope_features.'),
 '_components_consistent':('{v} confere com os componentes da definição configurada','booleano','Checagens components/component_units da regressora.'),
 '_admissible':('Valor de {v} admissível para estimação','booleano','Finito, conhecido na formação, consistente com os componentes e sem escopo misto; não admissível fica NA na cópia winsorizada.'),
}


def suffix_dictionary_entry(column,defined):
    """Dictionary row of a metadata column whose regressor is documented, or of a price provenance column; None otherwise."""
    for suffix,(definition,unit,limitation) in SUFFIX_DICTIONARY.items():
        if column.endswith(suffix) and column[:-len(suffix)] in defined:
            v=column[:-len(suffix)]
            return dict(variable=column,definition=definition.format(v=v),formula='',unit=unit,limitation=limitation)
    for prefix,side in (('source_entry_','entrada'),('source_exit_','saída')):
        if column.startswith(prefix):
            return dict(variable=column,definition=f'Proveniência do preço de {side} na tabela de retornos da formação: {column[len(prefix):]}',formula='',unit='texto',
                        limitation='Conferida contra o painel na preparação (junção congelada).')
    return None
