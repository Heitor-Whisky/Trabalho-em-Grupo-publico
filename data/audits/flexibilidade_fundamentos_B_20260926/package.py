"""Versioned research delivery, reusing the public documented exporter.

No formula is calculated here: analytical values come exclusively from the
signed productive run. Market products are joined unchanged by validated keys.
"""
from pathlib import Path
import os
import json,hashlib
import polars as pl
from marketdata.services.analytical_export import export_bytes
O=Path(__file__).resolve().parent;ROOT=O.parents[2];B=O.parent/'continuidade_fundamentos_B_20260918';E=ROOT/'data/exports/mestrado_20260916_200025';RUN=Path(os.environ.get('MARKETDATA_DELIVERY_RUN',str(O/'regenerated_v4')));KEY=['company_id','reference_date']
def save(name,f):
    f.write_parquet(O/(name+'.parquet'),compression='zstd');(O/(name+'.csv')).write_bytes(export_bytes(f,'csv'))
def category(reason):
    text=' '.join([] if reason is None else list(reason))
    if any(x in text for x in ['conflict','incompatible','reconciliation']):return 'Conflito ou incompatibilidade nos componentes; conferir linhagem exata'
    if any(x in text for x in ['scope','DVA','DDA','construction']):return 'Abrangência de D&A/operações não comprovada ou divergente'
    if any(x in text for x in ['denominator','tax_rate','pretax','positive_']):return 'Denominador ou hipótese tributária fora do domínio definido'
    if any(x in text for x in ['restatement','basis','break']):return 'Comparabilidade insuficiente após revisão ou limite documental'
    if any(x in text for x in ['missing','not_available','not_mapped','unknown','not_reported']):return 'Componente não localizado/mapeado para a janela e corte; não presume ausência na fonte'
    return 'Restrição específica mantida; consultar códigos e componentes na camada longa'
def main():
    manifest=json.loads((RUN/'regeneration_manifest.json').read_text('utf8'))
    old=pl.read_parquet(O.parent/'recuperacao_cobertura_B_20260926/painel_fundamentos.parquet');wide=pl.read_parquet(RUN/'analytical_wide.parquet')
    analytic=pl.scan_parquet(RUN/'analytical_long.parquet')
    temporal=[c for c in ['knowledge_date','observation_document'] if c in old.columns]
    if temporal:
        context=analytic.select(KEY+temporal).unique().collect()
        assert not context.select(KEY).is_duplicated().any()
        joined=context.join(old.select(KEY+temporal),on=KEY,suffix='_before',validate='1:1')
        for c in temporal:assert joined.select(pl.col(c).eq_missing(pl.col(c+'_before')).all()).item(),('Changed observation context',c)
    variables=sorted(analytic.select('variable').unique().collect()['variable'].to_list())
    frozen=[x for x in old.columns if x not in variables and x not in ['comparability_policy','comparability_policy_version','comparability_policy_sha256']]
    assert wide.select(KEY).is_duplicated().sum()==0
    assert wide.select(KEY).join(old.select(KEY),on=KEY,how='anti').height==0
    panel=old.select(frozen).join(wide,on=KEY,how='left',validate='1:1')
    assert panel.height==old.height==14106 and panel['company_id'].n_unique()==277
    liquidity=pl.read_parquet(O.parent/'recuperacao_cobertura_B_20260926/liquidez_janelas.parquet').select(KEY+['window_start','window_end','effective_start','effective_end','expected_sessions','covered_sessions','traded_sessions'])
    panel=panel.sort(KEY)  # Frozen liquidity fields already present in v3.
    for c in frozen:assert panel.select(KEY+[c] if c not in KEY else KEY).sort(KEY).equals(old.select(KEY+[c] if c not in KEY else KEY).sort(KEY)),c
    save('painel_fundamentos',panel)
    save('cenario_presenca95',panel.filter(pl.col('liquidity_95')==True))
    values=analytic.select(KEY+['variable','value','status','reasons','formula','evidence_class','hypothesis_dependent','knowledge_date','observation_document']).collect()
    before=old.unpivot(on=[v for v in variables if v in old.columns],index=KEY,variable_name='variable',value_name='previous_value')
    old_routes=pl.scan_parquet(O.parent/'recuperacao_cobertura_B_20260926/validated_final/analytical_long.parquet').select(KEY+['variable',pl.col('formula').alias('previous_formula')]).collect()
    comparison=values.join(before,on=KEY+['variable'],how='left',validate='1:1').join(old_routes,on=KEY+['variable'],how='left',validate='1:1').with_columns(
        pl.when(~pl.col('variable').is_in(old.columns)).then(pl.lit('Nova variante estimada')).when(pl.col('value').is_null()&pl.col('previous_value').is_null()).then(pl.lit('Nula preservada'))
        .when(pl.col('value').is_not_null()&pl.col('previous_value').is_null()).then(pl.lit('Recuperada'))
        .when(pl.col('value').is_null()&pl.col('previous_value').is_not_null()).then(pl.lit('Restringida'))
        .when(pl.col('value')==pl.col('previous_value')).then(pl.lit('Preservada')).otherwise(pl.lit('Alterada')).alias('change'),
        pl.col('reasons').map_elements(category,return_dtype=pl.String).alias('explanation'),
        (pl.col('value')-pl.col('previous_value')).alias('numeric_difference'))
    comparison=comparison.with_columns(pl.when(pl.col('previous_formula').str.contains('panel_continuity|over_positive_assets$|over_positive_equity_total$|prior_year_ttm_at_observation_cutoff')).then(pl.lit('Pós-processamento antigo sem contrato integrado; recalculado no corte e definição corretos')).when(pl.col('variable').is_in(['roa_ttm','roe_total_ttm','asset_turnover_ttm','cfo_assets_ttm','net_debt_ebitda'])).then(pl.lit('Definição explícita e dependências atualizadas conjuntamente')).otherwise(pl.lit('Cenário com tolerância de quatro unidades da escala de origem, nomenclatura normalizada e estimativa separada; conferir as comparações e a rota selecionada na linhagem')).alias('change_context'))
    save('comparacao_celulas',comparison)
    save('comparacao_resumo',comparison.group_by('variable','change').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies')).sort('variable','change'))
    missing=values.filter(pl.col('value').is_null()).with_columns(pl.col('reasons').map_elements(category,return_dtype=pl.String).alias('explanation'))
    save('catalogo_ausencias',missing)
    save('ausencias_resumo',missing.group_by('variable','reasons','explanation').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies')).sort('observations',descending=True))
    val=values.join(panel.select(KEY+['liquidity_95','name']),on=KEY,validate='m:1').with_columns(pl.col('reference_date').str.slice(0,4).alias('year'),pl.col('reference_date').str.to_date().dt.quarter().alias('quarter'))
    for suffix,groups in [('variavel',['variable']),('ano',['variable','year']),('trimestre',['variable','quarter']),('empresa',['variable','company_id','name'])]:
        result=[]
        for label,frame in [('Base completa',val),('Presença 95%',val.filter(pl.col('liquidity_95')==True))]:
            result.append(frame.group_by(groups).agg(pl.len().alias('observations'),pl.col('value').count().alias('available'),pl.col('company_id').filter(pl.col('value').is_not_null()).n_unique().alias('companies_with_value'),pl.col('hypothesis_dependent').filter(pl.col('value').is_not_null()).sum().alias('hypothesis_values')).with_columns(pl.lit(label).alias('scenario')))
        save('cobertura_'+suffix,pl.concat(result).sort(['scenario']+groups))
    sets={v:[v] for v in ['ebitda_ttm','ebitda_margin','net_debt_ebitda','capex_ttm','fcf_ttm','roic','roic_proxy','roic_research','net_income_total_ttm','roa_ttm','roe_total_ttm','asset_turnover_ttm','cfo_assets_ttm']}
    sets.update({'Seis + lucro total':['roic_research','ebitda_ttm','ebitda_margin','net_debt_ebitda_identified','capex_ttm','fcf_ttm','net_income_total_ttm'],
        'Seis estimados + lucro total':['roic_research','ebitda_estimated_ttm','ebitda_margin_estimated','net_debt_ebitda_estimated_identified','capex_ttm','fcf_ttm','net_income_total_ttm'], 'Margem EBITDA + dívida identificada':['ebitda_margin','net_debt_ebitda_identified'],'ROIC pesquisa + margem EBITDA':['roic_research','ebitda_margin'],'Capex + FCF':['capex_ttm','fcf_ttm'],
        'Margem EBIT + crescimento + ROA':['ebit_margin_ttm','revenue_ttm_yoy','roa_ttm'], 'Margem líquida + crescimento + giro':['net_margin_ttm','revenue_ttm_yoy','asset_turnover_ttm']})
    joint=[];joint_year=[]
    for version,frame in [('Anterior',old),('Nova candidata',panel)]:
        for scenario in ['Completa','95%']:
            universe=frame if scenario=='Completa' else frame.filter(pl.col('liquidity_95')==True)
            for label,components in sets.items():
                if any(c not in universe.columns for c in components):continue
                for h in [3,6,12]:
                    sub=universe.drop_nulls(components+[f'return_yahoo_adj_{h}m'])
                    late=sub.filter((pl.col('knowledge_date').str.to_date()-pl.col('reference_date').str.to_date()).dt.total_days()>365).height
                    joint.append(dict(version=version,scenario=scenario,specification=label,variables=';'.join(components),horizon=h,observations=sub.height,companies=sub['company_id'].n_unique(),late_receipts=late,missing_original_versions=int(sub['first_version_missing_alert'].sum())))
                    for year,group in sub.with_columns(pl.col('reference_date').str.slice(0,4).alias('year')).group_by('year'):
                        joint_year.append(dict(version=version,scenario=scenario,specification=label,horizon=h,year=year[0],observations=group.height,companies=group['company_id'].n_unique()))
    save('cobertura_conjunta',pl.DataFrame(joint));save('cobertura_conjunta_ano',pl.DataFrame(joint_year))
    # Continuity diagnostic, not a filling rule or new eligibility criterion.
    continuity=[]
    for (company,variable),frame in values.sort(KEY).group_by(['company_id','variable'],maintain_order=True):
        ordered=frame.sort('reference_date');valid=ordered.filter(pl.col('value').is_not_null());first=valid['reference_date'].min();last=valid['reference_date'].max()
        internal=ordered.filter(pl.col('value').is_null()&(pl.col('reference_date')>first)&(pl.col('reference_date')<last)) if first else ordered.head(0)
        tail=ordered.filter(pl.col('value').is_null()&(pl.col('reference_date')>last)) if last else ordered.head(0)
        continuity.append(dict(company_id=company,variable=variable,observations=ordered.height,available=valid.height,first=first,last=last,internal_gaps=internal.height,tail_gaps=tail.height))
    save('continuidade',pl.DataFrame(continuity))
    # Years absent from the panel remain a diagnostic; do not create observations.
    grid=panel.select('company_id').unique().join(pl.DataFrame({'reference_date':[f'{y}-{m:02d}-{d}' for y in range(2011,2026) for m,d in [(3,31),(6,30),(9,30),(12,31)]]}),how='cross')
    save('periodos_fora_grade_existente',grid.join(panel.select(KEY),on=KEY,how='anti').with_columns(pl.lit('Sem observação congelada; avaliar início/fim e exercício fiscal antes de classificar falta documental.').alias('status')))
    tax=[]
    for version,frame in [('Anterior',old),('Nova candidata',panel)]:
        s=frame.filter(pl.col('liquidity_95')==True).with_columns(pl.when(pl.col('profit_before_tax_ttm').is_null()).then(pl.lit('Ausente')).when(pl.col('profit_before_tax_ttm')<0).then(pl.lit('Prejuízo antes dos tributos')).when(pl.col('profit_before_tax_ttm')==0).then(pl.lit('Zero')).otherwise(pl.lit('Lucro antes dos tributos')).alias('tax_group'))
        tax.extend(s.group_by('tax_group').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies'),pl.col('roic_research').count().alias('research_roic_available')).with_columns(pl.lit(version).alias('version')).to_dicts())
    save('selecao_roic_tributos',pl.DataFrame(tax))
    metadata=pl.read_parquet(O.parent/'recuperacao_cobertura_B_20260926/dicionario.parquet').to_dicts()
    formulas={'roa_ttm':'Lucro total TTM ÷ [(ativo atual + ativo 12 meses antes, conhecido no corte) ÷ 2]. Sem fallback para saldo final.',
        'roe_total_ttm':'Lucro total TTM ÷ [(PL total atual + PL total 12 meses antes, conhecido no corte) ÷ 2]. Sem fallback para saldo final.',
        'asset_turnover_ttm':'Receita líquida TTM ÷ ativo total médio dos extremos separados por 12 meses.',
        'cfo_assets_ttm':'FCO TTM ÷ ativo total médio dos extremos separados por 12 meses.',
        'net_debt_ebitda':'Alias explícito de dívida financeira identificada menos disponibilidades elegíveis, dividido por EBITDA TTM positivo. Não alterna com variantes de arrendamentos.'}
    for r in metadata:
        if r['variable'] in formulas:r['formula']=formulas[r['variable']]
        if r['variable'] in ['assets_average','equity_total_average']:
            r['definition']='Média das posições atual e de doze meses antes, ambas disponíveis no corte. Preserva a restrição metodológica preexistente para extremos não positivos; não usa saldo final como substituto.'
            r['formula']='(posição atual + posição de doze meses antes conhecida no corte) / 2. Ambos os extremos precisam estar disponíveis e ser positivos segundo a configuração preservada.'
        if r['variable']=='net_debt_ebitda':r['label']='Dívida identificada líquida / EBITDA — alias';r['definition']='Mesma definição e mesmo valor de net_debt_ebitda_identified. Inclusão de arrendamentos só até a abrangência comprovada da dívida identificada.'
        if r['variable']=='net_debt':r['label']='Dívida líquida com arrendamentos — variante histórica';r['definition']='Alias histórico de net_debt_with_leases; não é o numerador do múltiplo genérico identificado.'
        if r['variable'] in ['ebitda','ebitda_ttm']:
            r['definition']='EBIT TTM acrescido de depreciação, amortização e exaustão comprovadamente compatíveis com o resultado e a mesma janela. Não é EBITDA ajustado divulgado.'
            r['formula']='ebit_ttm + dda_income_ttm. DVA/DFC são candidatos separados, não parcelas a somar entre si. D&A sem abrangência sustentada mantém o EBITDA nulo.'
        if r['variable']=='roic_research':
            r['definition']='Estimativa que aplica ao EBIT a taxa efetiva total sobre lucro antes dos tributos positivo. Não é tributo operacional reportado nem ROIC estrito.'
            r['formula']='EBIT TTM × (1 − taxa efetiva total) ÷ capital investido médio. Taxa = −tributos TTM / resultado antes dos tributos TTM, válida apenas no intervalo [0,1], sem truncamento ou substituição normativa. Capital = PL + dívida financeira identificada − caixa elegível, média atual/t−12 meses.'
        if r['variable'] in ['capex','capex_ttm']:
            r['definition']='Desembolsos brutos de caixa por aquisição de imobilizado e intangível. Exclui aquisições de empresas, aplicações, alienações e adições sem caixa. Componente parcial permanece separado.'
        if r['variable'] in ['fcf','fcf_ttm']:
            r['definition']='FCF após Capex. FCO TTM menos Capex bruto TTM compatível; valores negativos permanecem negativos. Não é automaticamente FCFF nem FCFE.'
        r['restriction_note']='Componentes ausentes, restritos ou incompatíveis mantêm o resultado nulo. Política B pode usar continuidade explicitamente hipotética; consultar linhagem.'
    from estimated_metadata import extend_dictionary
    metadata=extend_dictionary(metadata)
    save('dicionario',pl.DataFrame(metadata))
    summary={'run_id':manifest['run_id'],'companies':277,'observations':14106,'variables':len(variables),'scenario95':{'observations':panel.filter(pl.col('liquidity_95')==True).height,'companies':panel.filter(pl.col('liquidity_95')==True)['company_id'].n_unique()},'changes':dict(comparison.group_by('change').len().iter_rows()),'market_columns_preserved':len(frozen)-2,'baseline':'v4','estimated_fields_added':len([v for v in variables if v not in old.columns]),'old_indicator_fallback':False,'joint95_12m':next(x for x in joint if x['version']=='Nova candidata' and x['scenario']=='95%' and x['horizon']==12 and x['specification']=='Seis + lucro total')}
    (O/'delivery_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf8');print(summary)
if __name__=='__main__':main()
