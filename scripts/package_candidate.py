"""Package a regenerated candidate against a frozen baseline; no analytical formulas."""
import argparse,json,shutil,sys
from pathlib import Path
import polars as pl
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from marketdata.services.quarterly_research import dump,save_table
from marketdata.services.analytical_export import export_bytes
from marketdata.utils.files import compute_file_sha256 as sha
K=['company_id','reference_date'];KEY=K+['variable']


def package(out,base):
    new=pl.scan_parquet(out/'analytical_long.parquet');old=pl.scan_parquet(base/'analytical_long.parquet')
    contract=K+['knowledge_date','observation_document','filing_version','consolidated']
    nobs=new.select(contract).unique().collect().sort(K);bobs=old.select(contract).unique().collect().sort(K)
    assert nobs.equals(bobs),'Observation/cutoff contract changed'
    variables=sorted(new.select('variable').unique().collect()['variable'].to_list())
    prior_variables=sorted(old.select('variable').unique().collect()['variable'].to_list())
    nk=new.select(KEY).collect();bk=old.select(KEY).collect()
    assert not nk.is_duplicated().any() and not bk.is_duplicated().any()
    added=nk.join(bk,on=KEY,how='anti');removed=bk.join(nk,on=KEY,how='anti')
    save_table(out/'linhas_adicionadas.parquet',added);save_table(out/'linhas_ausentes.parquet',removed)
    dump(out/'schema_comparison.json',{'added_variables':sorted(set(variables)-set(prior_variables)),
        'missing_variables':sorted(set(prior_variables)-set(variables)),'added_rows':added.height,'missing_rows':removed.height})
    assert not added.height and not removed.height and variables==prior_variables
    fields=KEY+['value','reasons','formula','canonical_components','knowledge_date','observation_document','filing_version']
    compare=new.select(fields).join(old.select(fields),on=KEY,validate='1:1',suffix='_v4').with_columns(
        pl.when(pl.col('value_v4').is_null()&pl.col('value').is_null()).then(pl.lit('nulo_preservado'))
        .when(pl.col('value_v4').is_null()).then(pl.lit('recuperado'))
        .when(pl.col('value').is_null()).then(pl.lit('restringido'))
        .when(pl.col('value')!=pl.col('value_v4')).then(pl.lit('numerico_alterado'))
        .otherwise(pl.lit('valor_preservado')).alias('change'))
    compare.sink_parquet(out/'comparacao_celulas_v4.parquet')
    changes=compare.filter(pl.col('change').is_in(['recuperado','restringido','numerico_alterado']))
    changes.sink_parquet(out/'alteracoes.parquet')
    flat=changes.select(KEY+['value_v4','value','change','formula_v4','formula',pl.col('reasons').list.join(';'),pl.col('reasons_v4').list.join(';')])
    flat.sink_csv(out/'alteracoes.csv')
    summary=compare.group_by('change').agg(pl.len().alias('cells'),pl.col('company_id').n_unique().alias('companies')).collect()
    save_table(out/'comparacao_resumo.parquet',summary)
    for dims,label in [(['company_id','change'],'companhia'),(['variable','change'],'variavel')]:
        save_table(out/f'comparacao_{label}.parquet',compare.group_by(dims).agg(pl.len().alias('cells')).collect().sort(dims))
    wide=pl.read_parquet(out/'analytical_wide.parquet');before=pl.read_parquet(base/'painel_integrado.parquet')
    metadata=[c for c in before.columns if c not in variables]
    panel=before.select(metadata).join(wide,on=K,validate='1:1',maintain_order='left').select(before.columns)
    assert panel.select(metadata).equals(before.select(metadata)) and panel.height==before.height
    assert not panel.select(K).is_duplicated().any()
    companies=pl.read_parquet(base/'empresas_277.parquet')
    assert set(panel['company_id'])==set(companies['company_id'])
    save_table(out/'painel_integrado.parquet',panel)
    (out/'painel_integrado.csv').write_bytes(export_bytes(panel,'csv'))
    shutil.copyfile(out/'analytical_long.parquet',out/'indicadores_restricoes_longos.parquet')
    retained=['empresas_277.parquet','excluidas_60.parquet','retornos_por_horizonte.parquet','configuracao_retornos_preservada.json',
        'alertas_retornos_sem_negocio.parquet','MAPT4_alertas_preservados.parquet','correcoes_documentadas_v2.json',
        'account_controls.parquet','correcoes_corroboradas.parquet','pendencias_documento_conta.parquet','controls.parquet']
    preserved={}
    for name in retained:
        shutil.copyfile(base/name,out/name);assert sha(base/name)==sha(out/name);preserved[name]=sha(base/name)
    # Full availability table remains in Parquet; Excel gets explicit summaries.
    available=new.select(KEY+['value','status','reasons','document_type']).with_columns(pl.col('reference_date').str.slice(0,4).alias('year'),
        ((pl.col('reference_date').str.slice(5,2).cast(pl.Int32)-1)//3+1).alias('quarter'),pl.col('value').is_not_null().alias('available'))
    available.sink_parquet(out/'disponibilidade.parquet')
    for dims,label in [(['variable'],'variavel'),(['company_id','variable'],'companhia_variavel'),(['variable','year'],'ano'),
            (['variable','quarter'],'trimestre'),(['variable','year','quarter'],'ano_trimestre'),(['company_id'],'companhia'),
            (['variable','document_type'],'documento'),(['document_type','quarter'],'documento_trimestre')]:
        table=available.group_by(dims).agg(pl.len().alias('cells'),pl.col('available').sum().alias('available'),
            (pl.col('value')<0).sum().alias('negative_values'),(pl.col('value')==0).sum().alias('explicit_zeros')).collect().sort(dims)
        table=table.with_columns((pl.col('available')/pl.col('cells')).alias('fraction'))
        save_table(out/f'cobertura_{label}.parquet',table);table.write_csv(out/f'cobertura_{label}.csv')
    anyobs=available.group_by(K).agg(pl.col('available').any().alias('any')).collect()
    sample=pl.read_parquet('data/research/round5/selection.parquet');ref=pl.read_parquet('data/research/round5/companies_reference.parquet')
    selected=ref.filter(pl.col('selected'));notselected=ref.filter(~pl.col('selected'))
    assert set(selected['internal_company_id'])==set(sample['company_id'])
    excluded=pl.read_parquet(base/'excluidas_60.parquet')
    assert set(companies['company_id']).isdisjoint(set(excluded['company_id']))
    assert set(companies['company_id'])|set(excluded['company_id'])==set(sample['company_id'])
    assert set(sample.filter(pl.col('included'))['company_id'])==set(companies['company_id'])
    instruments=pl.read_parquet('data/research/round5/instruments_reference.parquet').filter(pl.col('internal_company_id').is_in(companies['company_id'].implode()))
    save_table(out/'instrumentos_historicos.parquet',instruments)
    ticks=instruments.group_by('internal_company_id').agg(pl.col('ticker').unique().sort().str.join('; ').alias('tickers'),pl.len().alias('historical_intervals'))
    companies=companies.join(ticks,left_on='company_id',right_on='internal_company_id',how='left',validate='1:1')
    save_table(out/'empresas_documentadas.parquet',companies)
    ref.select(pl.all()).write_parquet(out/'referencia_companhias_congelada.parquet')
    reference_date='Importação congelada em '+ref['imported_at'].min();reference_hash=ref['reference_id'].unique().to_list()
    stages=[{'etapa':'Referência externa congelada','entrada':None,'saida':ref.height,'data':reference_date,'criterio':'Linhas da aba Empresas; não equivale a todas as companhias B3','fonte':'referencia_companhias_congelada.parquet'},
      {'etapa':'Seleção declarada na referência','entrada':ref.height,'saida':selected.height,'data':reference_date,'criterio':'selected = true; crivo histórico declarado pela referência','fonte':'referencia_companhias_congelada.parquet'},
      {'etapa':'Fora dos critérios da referência','entrada':ref.height,'saida':notselected.height,'data':reference_date,'criterio':'selected = false; motivos por companhia preservados','fonte':'exclusoes_pendencias.parquet'},
      {'etapa':'Separadas para revisão na rodada 5','entrada':sample.height,'saida':excluded.height,'data':'Rodada 5; data da decisão não registrada separadamente','criterio':'Fronteiras/identidade instrumental não comprovadas; motivo individual preservado','fonte':'excluidas_60.parquet'},
      {'etapa':'Seleção congelada desta entrega','entrada':sample.height,'saida':companies.height,'data':'Rodada 5, preservada no v4','criterio':'included = true; sem novo filtro de indicador ou liquidez','fonte':'empresas_277.parquet'},
      {'etapa':'Observações companhia–período','entrada':companies.height,'saida':panel.height,'data':'2011–2025','criterio':'Documentos originais conhecidos; não é contagem de empresas','fonte':'painel_integrado.parquet'},
      {'etapa':'Contagem histórica 428','entrada':None,'saida':None,'data':'Não verificada','criterio':'Não localizada como universo reconciliável nos artefatos consultados; não participa de subtrações','fonte':'Lacuna documental'}]
    dump(out/'selecao_etapas.json',stages)
    pend=[]
    for r in notselected.to_dicts():pend.append({'company_id':r['internal_company_id'],'nome':r['nome_empresarial'],'etapa':'Referência','status':'Fora dos critérios','motivo':r['motivo_exclusao'] or r['status_elegibilidade'],'evidencia':f"referencia_companhias_congelada.parquet; linha {r['source_row']}"})
    for r in excluded.to_dicts():pend.append({'company_id':r['company_id'],'nome':r['name'],'etapa':'Rodada 5','status':'Separada para revisão','motivo':'; '.join(r['reasons']),'evidencia':'excluidas_60.parquet'})
    ccounts=pl.read_parquet(out/'cobertura_companhia.parquet').join(companies.select('company_id','name'),on='company_id',validate='1:1')
    for r in ccounts.filter(pl.col('available')<pl.col('cells')).to_dicts():pend.append({'company_id':r['company_id'],'nome':r['name'],'etapa':'Indicadores desta candidata','status':'Mantida; cobertura parcial' if r['available'] else 'Mantida; sem indicador disponível','motivo':f"{r['cells']-r['available']} células indisponíveis de {r['cells']}; não implica exclusão da companhia",'evidencia':'disponibilidade.parquet; indicadores_restricoes_longos.parquet'})
    save_table(out/'exclusoes_pendencias.parquet',pl.DataFrame(pend))
    returns=pl.read_parquet(out/'retornos_por_horizonte.parquet')
    retcounts=returns.group_by('horizon_months').agg(pl.col('return_yahoo_adj').is_not_null().sum().alias('available'),pl.len().alias('windows'))
    save_table(out/'cobertura_retornos.parquet',retcounts)
    # Cutoff audit uses actual dependency IDs, not rejected alternative-route evidence.
    caches=['data/research/round6/candidate_accounts.parquet','data/research/round9/analytics/candidate_accounts.parquet','data/research/round10/analytics/candidate_accounts.parquet']
    origins=pl.concat([pl.scan_parquet(p).select('canonical_id','filing_date') for p in caches]).unique()
    uses=new.select('knowledge_date','canonical_components').explode('canonical_components').filter(pl.col('canonical_components').is_not_null()).join(origins,left_on='canonical_components',right_on='canonical_id',how='left')
    temporal=uses.select((pl.col('filing_date')>pl.col('knowledge_date')).sum().alias('future_origins'),pl.col('filing_date').is_null().sum().alias('undated_origins')).collect().row(0,named=True)
    assert temporal=={'future_origins':0,'undated_origins':0},temporal
    gpa=new.filter((pl.col('company_id')=='BR_CVM_014826')&(((pl.col('reference_date')=='2022-12-31')&pl.col('variable').is_in(['revenue_quarter','round7__revenue_quarter']))|((pl.col('reference_date')=='2023-09-30')&(pl.col('variable')=='revenue_ttm_yoy')))).collect()
    assert gpa.height==3 and gpa['value'].null_count()==3
    save_table(out/'verificacao_GPA.parquet',gpa)
    weg=new.filter((pl.col('company_id')=='BR_CVM_005410')&(pl.col('reference_date')=='2023-12-31')&pl.col('variable').is_in(['round7__revenue_ttm','round7__ebit_ttm','net_income_total_ttm','round7__revenue_quarter'])).collect()
    assert weg.filter(pl.col('variable')=='round7__revenue_quarter')['value'][0] is None
    assert weg.filter(pl.col('variable')=='round7__revenue_ttm')['value'][0]==32503601000
    save_table(out/'verificacao_WEG.parquet',weg)
    observed=anyobs.filter(pl.col('any'))
    summarydata={'companies':companies.height,'observations':panel.height,'variables':len(variables),'cells':nk.height,
        'changes':summary.to_dicts(),'any_indicator_observations':observed.height,'any_indicator_companies':observed['company_id'].n_unique(),
        'selection':{'reference':ref.height,'reference_selected':selected.height,'reference_not_selected':notselected.height,'released':companies.height,'review':excluded.height,'reference_hash':reference_hash},
        'temporal':temporal,'frozen_metadata_identical':True,'retained_hashes':preserved,'returns':retcounts.to_dicts(),
        'candidate_not_promoted':True}
    dump(out/'package_validation.json',summarydata);print(json.dumps(summarydata,ensure_ascii=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--baseline',type=Path,required=True);a=p.parse_args();package(a.output,a.baseline)
