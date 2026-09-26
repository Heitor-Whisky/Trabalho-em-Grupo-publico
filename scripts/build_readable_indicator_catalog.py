"""External Portuguese research metadata; not a productive accounting rule set."""
import json,re,sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.exporting.metadata import export_preview,explain_restrictions
OUT=Path('data/audits/revisao_cobertura_ttm_ebitda_20260917')
V5=Path('data/exports/mestrado_20260916_200025/painel_candidato_v5')

def build(out):
    base=pl.read_parquet(V5/'dicionario_compartilhamento.parquet')
    variables=pl.scan_parquet(V5/'analytical_long.parquet').select('variable').unique().collect()['variable'].to_list()
    base=base.filter(pl.col('technical').is_in(variables))
    dictionary=json.loads(Path('data/research/round10/indicator_dictionary_v1.json').read_text(encoding='utf8'))
    labels={r['technical']:r['label'].replace(' (R$)','') for r in base.to_dicts()}
    formula={
      'assets_average':'(Ativo total atual + ativo total de doze meses antes) ÷ 2.',
      'equity_total_average':'(Patrimônio líquido total atual + patrimônio líquido total de doze meses antes) ÷ 2.',
      'asset_turnover_ttm':'Receita líquida dos últimos doze meses ÷ ativo total médio dos extremos anuais.',
      'cfo_assets_ttm':'Fluxo de caixa operacional dos últimos doze meses ÷ ativo total médio dos extremos anuais.',
      'ebit_margin_ttm':'EBIT dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses.',
      'net_margin_ttm':'Lucro líquido consolidado total dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses.',
      'revenue_ttm_yoy':'Receita dos últimos doze meses ÷ receita dos doze meses anteriores − 1; bases comparáveis e denominador positivo.',
      'roa_ttm':'Lucro líquido consolidado total dos últimos doze meses ÷ ativo total médio dos extremos anuais.',
      'roe_total_ttm':'Lucro líquido consolidado total dos últimos doze meses ÷ patrimônio líquido total médio dos extremos anuais.',
      'ebitda_margin':'EBITDA calculado dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses.',
      'gross_debt_reported':'Total financeiro de curto prazo + total financeiro de longo prazo, sem adicionar suas subcontas.',
      'financial_debt_identified':'Total financeiro identificado de curto prazo + total financeiro identificado de longo prazo.',
      'gross_debt_with_leases':'Dívida financeira reportada + arrendamentos comprovadamente fora desse total.',
      'gross_debt_without_leases':'Dívida financeira reportada − arrendamentos comprovadamente incluídos nesse total.',
      'lease_inside':'Arrendamentos de curto prazo + arrendamentos de longo prazo identificados dentro dos totais financeiros.',
      'lease_total':'Arrendamentos identificados dentro dos totais financeiros + arrendamentos identificados fora deles.',
      'lease_liabilities_identified':'Arrendamentos identificados dentro dos totais financeiros + arrendamentos identificados fora deles.',
      'net_debt_identified':'Totais financeiros identificados − caixa e equivalentes elegíveis.',
      'net_debt_with_leases':'Dívida financeira com arrendamentos comprovados − disponibilidades elegíveis.',
      'net_debt_without_leases':'Dívida financeira excluindo arrendamentos comprovados − disponibilidades elegíveis.',
      'net_debt':'Dívida financeira da variante configurada com arrendamentos − disponibilidades elegíveis; esta variável não é trocada pela dívida identificada.',
      'invested_capital':'Patrimônio líquido total + dívida líquida da variante configurada com arrendamentos.',
      'invested_capital_prior_year':'Patrimônio líquido total de doze meses antes + dívida líquida da mesma variante nessa data.',
      'invested_capital_average':'(Capital investido atual + capital investido de doze meses antes) ÷ 2; ambas as posições devem ser positivas.',
      'invested_capital_research':'Patrimônio líquido total + dívida financeira identificada − disponibilidades elegíveis.',
      'invested_capital_research_average':'(Capital investido de pesquisa atual + capital investido de pesquisa de doze meses antes) ÷ 2; ambas as posições positivas.',
      'tax_rate_proxy':'− Tributos sobre o lucro reportados ÷ lucro antes dos tributos, ambos em doze meses; lucro positivo e taxa entre zero e um, sem truncamento.',
      'research_tax_rate':'− Tributos sobre o lucro reportados ÷ lucro antes dos tributos, ambos em doze meses; taxa efetiva total aplicada sob hipótese explícita.',
      'nopat':'EBIT dos últimos doze meses − tributos operacionais atribuídos e documentados para o mesmo período.',
      'nopat_proxy':'EBIT dos últimos doze meses × (1 − taxa efetiva total válida). Estimativa: tributo total não é necessariamente tributo operacional.',
      'nopat_research':'EBIT dos últimos doze meses × (1 − taxa efetiva total válida), segundo a convenção de pesquisa preservada.',
      'roic':'NOPAT com tributo operacional documentado ÷ capital investido médio da definição estrita; denominador positivo.',
      'roic_proxy':'NOPAT estimado pela taxa efetiva total ÷ capital investido médio da variante legada com arrendamentos.',
      'roic_research':'NOPAT estimado pela taxa efetiva total ÷ capital investido médio construído com a dívida financeira identificada.',
      'eligible_cash':'Caixa e equivalentes de caixa segundo o mapeamento; disponibilidades restritas identificadas exigem revisão da composição antes da dedução.',
      'operating_tax_ttm':'Tributos atribuíveis ao resultado operacional, documentados para os últimos doze meses. Não substituídos por 34% nem por tributo total.'}
    alias={'assets':'Ativo total','equity_total':'Patrimônio líquido consolidado total','net_income_total':'Lucro/prejuízo consolidado total, inclusive não controladores',
           'net_income_owners':'Lucro/prejuízo atribuível aos controladores','ebit':'Resultado antes do resultado financeiro e dos tributos sobre o lucro',
           'revenue':'Receita de venda de bens e/ou serviços','cfo':'Caixa líquido das atividades operacionais'}
    component_labels={
        'roic':'NOPAT com tributo operacional atribuído; patrimônio líquido total; dívida financeira e disponibilidades da variante estrita, nos dois extremos anuais.',
        'roic_proxy':'EBIT TTM; tributos totais e lucro antes dos tributos TTM; capital investido médio da variante legada com arrendamentos.',
        'roic_research':'EBIT TTM; tributos totais e lucro antes dos tributos TTM; patrimônio líquido total, dívida financeira identificada e disponibilidades nos dois extremos anuais.',
        'nopat':'EBIT TTM; tributos operacionais documentalmente atribuídos ao mesmo resultado.',
        'nopat_proxy':'EBIT TTM; taxa efetiva calculada com tributo total e lucro antes dos tributos compatíveis.',
        'nopat_research':'EBIT TTM; taxa efetiva total válida, identificada como hipótese tributária de pesquisa.',
        'research_tax_rate':'Tributos totais com sinal reportado; lucro antes dos tributos positivo; mesma janela de doze meses.',
        'tax_rate_proxy':'Tributos totais com sinal reportado; lucro antes dos tributos positivo; mesma janela de doze meses.',
        'asset_turnover_ttm':'Receita líquida TTM; ativo total atual e de doze meses antes.',
        'cfo_assets_ttm':'Caixa operacional TTM; ativo total atual e de doze meses antes.',
        'ebit_margin_ttm':'EBIT TTM; receita líquida TTM positiva.',
        'net_margin_ttm':'Lucro líquido consolidado total TTM; receita líquida TTM positiva.',
        'ebitda_margin':'EBITDA calculado TTM com D&A validada; receita líquida TTM positiva.',
        'revenue_ttm_yoy':'Receita TTM atual; receita TTM de doze meses antes disponível no corte atual; evidência de comparabilidade entre as bases.',
        'roa_ttm':'Lucro líquido consolidado total TTM; ativo total nos dois extremos anuais.',
        'roe_total_ttm':'Lucro líquido consolidado total TTM; patrimônio líquido total nos dois extremos anuais.'}
    result=[]
    for r in base.sort('technical').to_dicts():
        v=r['technical'];core=v.removeprefix('round7__');name=core.replace('_ttm_prior_year_at_current_cutoff','').replace('_prior_year_at_current_cutoff','').removesuffix('_quarter').removesuffix('_ttm')
        prior='prior_year' in v
        ttm=('_ttm' in v or core in {'ebitda','ebitda_margin','capex','fcf','roic','roic_proxy','roic_research','nopat','nopat_proxy','nopat_research','tax_rate_proxy','research_tax_rate'} or core.startswith('net_debt_ebitda'))
        quarter=v.endswith('_quarter')
        stock=not quarter and not ttm
        period=('Trimestre isolado, sem anualização.' if quarter else 'Doze meses exatos encerrados na referência.' if ttm else 'Posição na data de referência; não é fluxo acumulado.')
        if prior:period+=' Posição/janela de doze meses antes, com informações disponíveis no corte atual.'
        if 'average' in v:period='Média das posições nos dois extremos separados por doze meses; não é média de todos os dias.'
        rule=dictionary['components'].get(name)
        components=component_labels.get(core) or ('; '.join(rule['names']) if rule else alias.get(name,labels[v]))
        f=formula.get(core)
        if core.startswith('net_debt_ebitda'):
            variant='incluindo arrendamentos comprovados' if core.endswith('with_leases') else 'excluindo arrendamentos comprovados' if core.endswith('without_leases') else 'financeira identificada'
            components='Dívida líquida '+variant+'; EBITDA dos últimos doze meses'
            f='Dívida líquida '+variant+' ÷ EBITDA positivo dos últimos doze meses. Caixa líquido permanece negativo; EBITDA nulo, zero ou negativo impede o múltiplo.'
        elif name.startswith('ebitda_adjusted_disclosed'):
            f='Valor de EBITDA ajustado divulgado pela companhia, com reconciliação própria. Não calculado pelo programa e ainda não mapeado nesta série.';components='Reconciliação de EBITDA ajustado divulgada no documento da companhia.'
        elif name.startswith('ebitda_disclosed'):
            f='Valor de EBITDA divulgado pela companhia, preservado separadamente do cálculo do programa; ainda não mapeado nesta série.';components='Reconciliação de EBITDA não ajustado divulgada no documento da companhia.'
        elif name=='ebitda':
            f='EBIT + depreciação, amortização e exaustão compatíveis com esse resultado, na mesma janela. Não é EBITDA ajustado.';components='EBIT; depreciação, amortização e exaustão reconhecidas no resultado e com abrangência validada.'
        elif name=='dda_income':
            f='Depreciação, amortização e exaustão da DVA, com sinal de despesa convertido para positivo, somente após conciliar abrangência com a DRE.';components='D&A da DVA; retenções totais; valor adicionado bruto e líquido; construção própria; resultado continuado e total; DFC como confronto quando disponível.'
        elif name=='dda_dva':
            f='− Valor reportado da linha de depreciação, amortização e exaustão da DVA. É componente candidato; não autoriza automaticamente EBITDA.'
        elif name=='dda_dfc_candidate':
            f='Valor da D&A identificado na DFC. É candidato/confronto de abrangência, não soma automática ao EBIT.'
        elif name=='dda_rou_candidate':
            f='Depreciação de direito de uso identificada separadamente. Não adicionar novamente se já incluída em outro total.'
        elif name in {'capex','capex_combined'}:
            f='Desembolsos brutos de aquisição de imobilizado + intangível, ou total explícito que abranja ambos, sem somar total e partes.';components='Aquisições de imobilizado e intangível pagas em caixa; não inclui compras de empresas, aplicações financeiras ou adições sem caixa.'
        elif name.startswith('capex_'):
            asset='intangível' if 'intangible' in name else 'imobilizado'
            f='Desembolso de aquisição de '+asset+', expresso positivamente, com códigos equivalentes validados. A parte isolada não comprova Capex total.'
            components='Pagamentos por aquisição de '+asset+'; excluídas vendas de ativos, aquisições de empresas e adições sem caixa.'
        elif name=='fcf':
            f='Fluxo de caixa operacional − Capex bruto de caixa. É FCF após Capex; não é automaticamente FCFF nem FCFE.';components='Caixa operacional; aquisição de imobilizado e intangível em caixa.'
        if f is None:
            f=('Valor reportado de '+components+'. ' if stock else components+' na janela solicitada. ')
            if quarter:f+='Usar o trimestre reportado ou subtrair acumulados compatíveis; o quarto trimestre requer anual menos nove meses compatíveis.'
            elif ttm:f+='Priorizar total reportado para os doze meses exatos; alternativamente somar quatro trimestres compatíveis ou anual anterior + acumulado atual − acumulado comparável anterior, com ligação documental comprovada.'
        definition=labels[v]+'. '+('Medida calculada segundo a variante explicitada, não valor automaticamente divulgado pela companhia.' if core in formula or name in {'ebitda','fcf','capex','dda_income'} or core.startswith('net_debt_ebitda') else 'Conta ou componente identificado nas demonstrações, sujeito à qualidade e à disponibilidade temporal.')
        if 'owners' in v:definition+=' Representa apenas os controladores; não substituir pelo lucro consolidado total.'
        if 'net_income_total' in v:definition+=' Inclui a participação de não controladores; não substituir pelo lucro atribuível aos controladores.'
        scope='Companhia e regime consolidado, moeda e unidade compatíveis. Usar apenas documentos/versões disponíveis no corte. Preservar contas específicas e mapeamentos validados.'
        if 'roic' in v or 'nopat' in v:scope+=' A variante estrita, a aproximação legada e a convenção de pesquisa não são intercambiáveis; não se usa uma para preencher outra.'
        if 'debt' in v or 'lease' in v:scope+=' Inclusão de arrendamentos deve ser explicitada; ausência de detalhe não equivale a saldo zero.'
        unavailable='Pode faltar uma conta ou período no recorte, haver conflito de valores/escopo ou faltar evidência de comparabilidade. Cada motivo acompanha a observação; ausência não significa zero.'
        if 'dda' in v or 'ebitda' in v:unavailable+=' D&A capitalizada, construção própria, operações descontinuadas ou divergência DVA/DFC sem explicação impedem confirmar a abrangência. Anual válido não exige, sozinho, reconstruir trimestres.'
        if ttm:unavailable+=' Não anualizar períodos incompletos nem presumir continuidade porque não se observou reapresentação.'
        result.append({'technical':v,'label':r['label'],'definition_pt':definition,'formula_pt':f,'unit_pt':'reais (R$)' if r['unit']=='BRL' else r['unit'],
            'period_pt':period,'components_pt':components,'scope_pt':scope,'unavailable_pt':unavailable,
            'technical_formula_previous':r['formula_or_route'],'technical_dependencies_previous':r['dependencies'],'variant_id':r['variant'],
            'source':'CVM ITR/DFP e dicionários congelados; definições desta prévia não recalculam valores.'})
    explanations={
      'accounting_basis_context_insufficient':('evidencia_insuficiente','Falta uma ligação documental positiva entre os períodos utilizados. Ausência de reapresentação observada não comprova continuidade.'),
      'accounting_basis_unproven_after_restatement':('evidencia_insuficiente','Há reapresentação observada e não foi demonstrada uma ligação entre as bases dos documentos necessários.'),
      'incompatible_comparative_accounting_basis':('incompatibilidade_identificada','Períodos sobrepostos ou dimensões contábeis apresentam divergência; a combinação não é liberada.'),
      'account_period_not_available_at_cutoff':('dados_nao_localizados_no_recorte','Não foi localizado valor para o conceito e período exatos entre os documentos disponíveis no corte. Não comprova ausência em toda fonte pública.'),
      'mapping_or_source_unavailable':('evidencia_insuficiente','O componente não foi localizado pelo mapeamento validado. É necessário distinguir conta não mapeada de falta real na divulgação.'),
      'missing_or_restricted_component':('restricao_propagada','Um componente necessário está ausente ou restrito. A causa original deve ser consultada nas dependências; não é uma falha adicional independente.'),
      'own_construction_capitalized_DDA_scope_unresolved':('evidencia_insuficiente','A construção própria é informada ou sua abrangência não foi confirmada. Não se comprovou que toda D&A candidata foi reconhecida no resultado.'),
      'own_construction_quarter_scope_unresolved':('exigencia_de_implementacao_a_avaliar','O controle exigiu componentes trimestrais de construção própria. Com janela anual reportada válida, essa decomposição pode ser desnecessária; caso contrário, permanece pendência.'),
      'nonzero_or_unknown_discontinued_quarter':('exigencia_de_implementacao_a_avaliar','A verificação trimestral de operações descontinuadas não foi concluída. Verificar evidência anual exata e contradições reportadas antes de exigir uma decomposição.'),
      'continuing_operations_scope_unresolved':('incompatibilidade_ou_evidencia_insuficiente','Não foi conciliada a abrangência entre resultado continuado e total; a D&A da DVA pode incluir operações fora do EBIT utilizado.'),
      'own_construction_reported_scope_conflict':('evidencia_insuficiente','Subperíodo reportado contém construção própria não nula ou restrita. O total anual isolado não resolve essa evidência.'),
      'discontinued_reported_scope_conflict':('incompatibilidade_ou_evidencia_insuficiente','Um subperíodo reportado mostra operações descontinuadas ou conflito não resolvido; não usar total anual para ignorá-lo.'),
      'reported_subperiod_scope_conflict':('incompatibilidade_ou_evidencia_insuficiente','Existe evidência reportada de subperíodo incompatível ou restrita. Consulte seus valores, datas e fontes.'),
      'DVA_structure_not_reconciled':('incompatibilidade_ou_evidencia_insuficiente','Valor adicionado bruto mais retenções, com sinal original, não reconciliou com o valor adicionado líquido ou faltam componentes. A linhagem distingue divergência numérica de falta de valores; falta não é aprovação nem incompatibilidade comprovada.'),
      'DVA_other_retentions_or_scope_unknown':('evidencia_insuficiente','A linha de D&A não explica integralmente as retenções ou há componente de abrangência desconhecida.'),
      'known_DVA_DFC_scope_divergence':('incompatibilidade_identificada','D&A na DVA e DFC divergem sem composição documental que explique a abrangência; os valores não foram forçados à igualdade.'),
      'known_YTD_DVA_DFC_scope_divergence':('incompatibilidade_identificada','Acumulados reportados de D&A na DVA e DFC divergem sem explicação validada.'),
      'valid_ttm_routes_disagree':('incompatibilidade_identificada','Duas rotas que passaram seus controles produziram valores diferentes para a mesma janela de doze meses.'),
      'direct_derived_disagreement':('incompatibilidade_identificada','Valor reportado e derivação considerada comparável não conciliam dentro da tolerância documentada.'),
      'external_accounting_break_crossed':('restricao_preventiva_preservada','A janela cruza um limite contábil preventivo da configuração congelada. O evento não é, por si só, prova de mudança de identidade.'),
      'value_conflict':('incompatibilidade_identificada','Fontes candidatas válidas para a mesma chave contêm valores conflitantes; nenhuma foi escolhida arbitrariamente.'),
      'documentary_restriction':('incompatibilidade_identificada','Controle documental vigente restringe a conta no corte; seus dependentes também ficam indisponíveis.'),
      'accounting_reconciliation_divergence':('incompatibilidade_identificada','As contas da demonstração não conciliam segundo o controle documental vigente. A divergência afeta as contas identificadas e seus dependentes.'),
      'effective_tax_rate_outside_policy_range':('definicao_preservada','A taxa efetiva total está fora do intervalo interpretável da convenção preservada. Não foi limitada artificialmente a zero ou cem por cento nem substituída por 34%.'),
      'null_analytical_value':('restricao_propagada','A camada contábil tratada não liberou um valor analítico; o valor original e a causa permanecem nas evidências.'),
      'nonpositive_denominator':('definicao_preservada','O denominador não é positivo, conforme exige a fórmula desta medida. O valor original não foi substituído ou truncado.'),
      'incompatible_units_or_regime':('incompatibilidade_identificada','Regime, moeda ou escala dos componentes não satisfazem o contrato de compatibilidade.'),
      'incompatible_account_regime_currency_scale_or_method':('incompatibilidade_identificada','Conta/conceito, regime, moeda, escala ou método contábil dos componentes não são compatíveis.'),
      'disclosed_EBITDA_not_mapped':('funcionalidade_de_mapeamento_ausente','A série de EBITDA divulgado não está mapeada. Não foi preenchida usando o EBITDA calculado.'),
      'adjusted_disclosed_EBITDA_not_mapped':('funcionalidade_de_mapeamento_ausente','A série de EBITDA ajustado divulgado não está mapeada. Não foi confundida com EBITDA calculado.'),
      'operating_tax_attribution_not_disclosed':('evidencia_insuficiente','Não se identificou atribuição documental dos tributos ao resultado operacional. ROIC estrito permanece distinto das estimativas.')}
    catalog={'version':'readable-indicators-2','status':'preview_no_panel_promotion','indicators':result,
        'restrictions':{k:{'category':v[0],'explanation_pt':v[1]} for k,v in explanations.items()}}
    target=out/'indicator_metadata_pt_v2.json';target.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf8')
    export_preview(target,out/'dictionary_preview')
    changes=pl.read_parquet(out/'comparison_cells.parquet')
    explained=[]
    for r in changes.select('company_id','reference_date','variable','reasons').to_dicts():
        for e in explain_restrictions(r['reasons'],catalog):explained.append({k:r[k] for k in ['company_id','reference_date','variable']}|e)
    pl.DataFrame(explained,infer_schema_length=None).write_parquet(out/'restriction_explanations.parquet')
    spec={'workbook':'DICIONARIO_PREVIA.xlsx','metadata_catalog':'indicator_metadata_pt_v2.json','sheets':[{'name':'Dicionário','source':'@metadata','wrap':True,
        'columns':[{'field':k,'label':label,'width':55} for k,label in [('label','Indicador'),('definition_pt','Definição'),('formula_pt','Fórmula'),('unit_pt','Unidade'),('period_pt','Período'),('components_pt','Componentes'),('scope_pt','Abrangência'),('unavailable_pt','Indisponibilidade'),('technical','Código técnico')]]}]}
    (out/'dictionary_export_config.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf8')
    assert len(result)==109
    assert not any(re.search(r'calculation_json|semantic:|mapped:|canonical_components',r[f]) for r in result for f in ['definition_pt','formula_pt','components_pt','unavailable_pt'])
    print('109 readable metadata rows; preview separate from v5')

if __name__=='__main__':build(OUT)
