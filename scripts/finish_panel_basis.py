"""Integrate corrected fundamentals with unchanged frozen Yahoo returns."""
from pathlib import Path
import json,shutil
import polars as pl
from marketdata.services.quarterly_research import dump,save_table
from marketdata.utils.files import compute_file_sha256

OUT=Path('data/exports/mestrado_20260916_200025/painel_corrigido_v2');BASE=OUT.parent/'painel_integrado_v1';PREP=OUT.parent/'preparacao_painel_v1';KEYS=['company_id','reference_date']

def main():
    old=pl.scan_parquet(BASE/'indicadores_restricoes_longos.parquet');new=pl.scan_parquet(OUT/'analytical_long.parquet')
    contract=KEYS+['knowledge_date','observation_document','filing_version','consolidated']
    assert old.select(contract).unique().collect().sort(KEYS).equals(new.select(contract).unique().collect().sort(KEYS))
    fields=KEYS+['variable','value','status','reasons','formula','canonical_components']
    j=new.select(fields).join(old.select(fields),on=KEYS+['variable'],suffix='_before',validate='1:1').with_columns(
        pl.when(pl.col('value_before').is_not_null()&pl.col('value').is_null()).then(pl.lit('restringido'))
        .when(pl.col('value_before').is_null()&pl.col('value').is_not_null()).then(pl.lit('recuperado'))
        .when(pl.col('value_before').is_not_null()&pl.col('value').is_not_null()&(pl.col('value_before')!=pl.col('value'))).then(pl.lit('corrigido'))
        .when(pl.col('value').is_not_null()).then(pl.lit('preservado_valido')).otherwise(pl.lit('preservado_indisponivel')).alias('change'))
    summary=j.group_by('change').agg(pl.len().alias('values'),pl.col('company_id').n_unique().alias('companies')).collect()
    changes=j.filter(pl.col('change').is_in(['restringido','recuperado','corrigido'])).collect();save_table(OUT/'alteracoes_indicadores.parquet',changes)
    for dims,name in [(['company_id','change'],'alteracoes_por_companhia'),(['variable','change'],'alteracoes_por_indicador'),(['company_id','reference_date','change'],'alteracoes_por_observacao')]:save_table(OUT/(name+'.parquet'),changes.group_by(dims).agg(pl.len().alias('values')).sort(dims))
    wide=pl.read_parquet(OUT/'analytical_wide.parquet');variables=[c for c in wide.columns if c not in KEYS]
    before=pl.read_parquet(BASE/'painel_integrado.parquet')
    assert set(variables)==set(old.select('variable').unique().collect()['variable']) and len(variables)==109
    metadata=[c for c in before.columns if c not in variables]
    panel=before.select(metadata).join(wide,on=KEYS,validate='1:1').select(before.columns)
    assert panel.height==14106 and panel['company_id'].n_unique()==277 and not panel.select(KEYS).is_duplicated().any()
    assert panel.select(metadata).sort(KEYS).equals(before.select(metadata).sort(KEYS))
    save_table(OUT/'painel_integrado.parquet',panel)
    flat=panel.with_columns([pl.col(c).map_elements(lambda x:json.dumps(x.to_list(),ensure_ascii=False),return_dtype=pl.String).alias(c) for c,t in panel.schema.items() if isinstance(t,pl.List)])
    flat.write_csv(OUT/'painel_integrado.csv',null_value='')
    for name in ['retornos_por_horizonte.parquet','empresas_277.parquet','excluidas_60.parquet','configuracao.json']:
        dest='configuracao_retornos_preservada.json' if name=='configuracao.json' else name
        source=BASE/name
        if name=='configuracao.json' and not source.exists():source=BASE/'configuracao_retornos_preservada.json'
        shutil.copy2(source,OUT/dest);assert compute_file_sha256(source)==compute_file_sha256(OUT/dest)
    r=pl.read_parquet(OUT/'retornos_por_horizonte.parquet');cfg=json.loads((PREP/'configuracao.json').read_text(encoding='utf8'))
    matrices=[];annual=[]
    for label,source in [('antes',before),('depois',panel)]:
        for name,vs in cfg['sets'].items():
            available=source.select(KEYS+[pl.all_horizontal([pl.col(v).is_not_null()&pl.col(v).is_finite() for v in vs]).alias('fundamental_available')])
            joined=r.join(available,on=KEYS,validate='m:1')
            for h in [3,6,12]:
                for scenario in ['sem_filtro','50','80','95']:
                    ok=joined.filter((pl.col('horizon_months')==h)&pl.col('return_yahoo_adj').is_not_null()&pl.col('fundamental_available'))
                    if scenario!='sem_filtro':ok=ok.filter(pl.col('liquidity_'+scenario)==True)
                    matrices.append(dict(stage=label,set=name,variables=';'.join(vs),horizon=h,liquidity=scenario,observations=ok.height,companies=ok['company_id'].n_unique()))
                    for y in range(2011,2026):
                        ys=ok.filter(pl.col('year')==y);annual.append(dict(stage=label,set=name,horizon=h,liquidity=scenario,year=y,observations=ys.height,companies=ys['company_id'].n_unique()))
    save_table(OUT/'cobertura_conjunta.parquet',pl.DataFrame(matrices));save_table(OUT/'cobertura_por_ano.parquet',pl.DataFrame(annual))
    for dims,label in [(['variable'],'variavel'),(['variable','year'],'ano'),(['company_id','variable'],'companhia')]:
        outputs=[]
        for stage,frame in [('antes',old),('depois',new)]:
            outputs.append(frame.with_columns(pl.col('reference_date').str.slice(0,4).alias('year')).group_by(dims).agg(pl.len().alias('observations'),pl.col('value').is_not_null().sum().alias('available'),pl.col('company_id').filter(pl.col('value').is_not_null()).n_unique().alias('companies')).collect().with_columns(pl.lit(stage).alias('stage')))
        save_table(OUT/('cobertura_'+label+'.parquet'),pl.concat(outputs))
    audit=json.loads((OUT/'auditoria_recebida.json').read_text(encoding='utf8'))
    review=[dict(company_id=x[0],name=x[1],reference_date=x[2],variable=x[4],audit_value=x[5],audit_reason=x[7]) for x in audit.get('Revisar',[])[5:] if x[0]]
    if review:
        requested=pl.DataFrame(review)
        rev=requested.join(j.join(requested.lazy().select(KEYS+['variable']),on=KEYS+['variable'],how='semi').collect(),on=KEYS+['variable'],how='left',validate='m:1')
        rev=rev.with_columns(pl.when(pl.col('reasons').list.contains('accounting_basis_unproven_after_restatement')|pl.col('reasons').list.contains('incompatible_comparative_accounting_basis')).then(pl.lit('quebra_comparabilidade_ou_ponte_nao_comprovada'))
            .when(pl.col('change').is_in(['corrigido','recuperado'])).then(pl.lit('erro_transformacao_corrigido'))
            .otherwise(pl.lit('situacao_ainda_nao_comprovada_preservada')).alias('classification'))
        save_table(OUT/'revisoes_auditoria.parquet',rev)
    negatives=j.filter((pl.col('variable')=='revenue_quarter')&(pl.col('value_before')<0)).collect();save_table(OUT/'receitas_negativas.parquet',negatives)
    alerts=r.filter(pl.col('return_yahoo_adj').is_not_null()&((pl.col('entry_b3_business_observed')==False)|(pl.col('exit_b3_business_observed')==False)))
    save_table(OUT/'alertas_retornos_sem_negocio.parquet',alerts)
    mapt=alerts.filter((pl.col('ticker')=='MAPT4')&(pl.col('reference_date')=='2018-12-31'));assert mapt.height
    save_table(OUT/'MAPT4_alertas_preservados.parquet',mapt)
    new.select(pl.all()).with_columns((pl.col('value').is_not_null()&pl.col('value').is_finite()).alias('available')).sink_parquet(OUT/'indicadores_restricoes_longos.parquet')
    inherited=old.select('company_id','reference_date','variable','available').collect()
    current=new.select('company_id','reference_date','variable',(pl.col('value').is_not_null()&pl.col('value').is_finite()).alias('available')).collect()
    joint_any=[]
    for stage,fr in [('antes',inherited),('depois',current)]:
        eligible=fr.group_by(KEYS).agg(pl.col('available').any().alias('any')).filter(pl.col('any'))
        joint_any.append(dict(stage=stage,observations=eligible.height,companies=eligible['company_id'].n_unique()))
    dump(OUT/'resumo_correcao.json',dict(companies=277,observations=14106,variables=109,values=summary.to_dicts(),any_fundamental=joint_any,affected_observations=changes.select(KEYS).unique().height,affected_companies=changes['company_id'].n_unique(),negative_revenue_cases=negatives.height,returns_preserved_sha256=compute_file_sha256(BASE/'retornos_por_horizonte.parquet'),return_alerts=alerts.height,mapt4=mapt.select(KEYS+['horizon_months','return_yahoo_adj','entry_b3_business_observed','exit_b3_business_observed']).to_dicts()))
    print(json.dumps(json.loads((OUT/'resumo_correcao.json').read_text()),ensure_ascii=False),flush=True)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,default=OUT);parser.add_argument('--baseline',type=Path,default=BASE)
    args=parser.parse_args();OUT=args.output;BASE=args.baseline;main()
