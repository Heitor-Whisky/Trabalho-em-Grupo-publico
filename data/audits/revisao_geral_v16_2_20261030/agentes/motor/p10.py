import polars as pl, json, sys
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(50); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
A=R+"/data/audits/v16_20261028"
pol=json.load(open(R+"/data/audits/v16_2_20261030/scope_policy_v16_2.json",encoding='utf8'))
cfg=json.load(open(A+"/current_config_v16.json",encoding='utf8'))
print('rj exclu',[e for e in cfg['method_invariant_cash_flow_totals']['exclude'] if e['company_id'] in('BR_CVM_022330','BR_CVM_015253')])
docs=pl.read_parquet(A+"/documents_v16.parquet",columns=['document_key','company_id','document_type','reference_date','filing_version','filing_date','regimes','has_original'])
ents=pol['operand_level_individual_equivalent']
keys=[e['document_key'] for e in ents]
d=docs.filter(pl.col('document_key').is_in(keys))
print('entradas',len(ents),'docs achados',d.height)
# versao anterior
res=[]
dd=docs.to_dicts()
by={}
for x in dd: by.setdefault((x['company_id'],x['document_type'],x['reference_date']),[]).append(x)
for e in ents:
    k=e['document_key'].split('|')
    xs=sorted(by.get((k[0],k[1],k[2]),[]),key=lambda x:(x['filing_date'] or '',x['filing_version']))
    me=[x for x in xs if x['document_key']==e['document_key']]
    earlier=[x for x in xs if me and (x['filing_date'] or '')<(me[0]['filing_date'] or '')]
    if earlier and any(not any(z['document_key']==x['document_key'] for z in ents) for x in earlier):
        res.append({'entry':e['document_key'].split('|',1)[1],'first':xs[0]['document_key'].split('|',1)[1],'first_date':xs[0]['filing_date'],'ev':e['evidence_available_date'],'first_regimes':xs[0]['regimes'],'has_orig':xs[0]['has_original']})
print(len(res));print(pl.DataFrame(res))
# janelas recusadas
acc=pl.scan_parquet(A+"/current_candidate_accounts_v16.parquet").filter(pl.col('document_key').is_in(keys)).select('document_key','consolidated','statement_type','start_date','end_date','exercise_order','analytic_value','quality_status').collect()
ref=[]
for e in ents:
    for w in e['restricted_windows']:
        st=[s.split(':')[0] for s in w['statements'].split(',')]
        g=acc.filter(pl.col('document_key')==e['document_key'],pl.col('start_date').eq_missing(pl.lit(w['start_date'])),pl.col('end_date')==w['end_date'],pl.col('exercise_order')==w['exercise_order'],pl.col('statement_type').is_in(st))
        live=g.filter(pl.col('consolidated')==True,pl.col('quality_status')=='available',pl.col('analytic_value')!=0).height
        ind=g.filter(pl.col('consolidated')==False).height
        cons=g.filter(pl.col('consolidated')==True).height
        if live or not ind: ref.append((e['document_key'].split('|',1)[1],w['start_date'],w['end_date'],w['statements'][:40],'live',live,'ind',ind,'cons',cons))
print('janelas recusadas na amostra de contas candidatas',len(ref))
for r in ref[:15]: print(r)
# unidades: saltos em painel
p=pl.scan_parquet(R+"/data/exports/v16_2_20261030/painel_fundamentos.parquet")
n=p.collect_schema().names()
print([c for c in n if c in('total_assets','assets','equity','revenue_ttm','revenue_quarter')])
v=[c for c in ('revenue_ttm','assets','equity','total_assets') if c in n]
w=p.select('company_id','reference_date',*v).collect().sort('company_id','reference_date')
for c in v:
    x=w.with_columns((pl.col(c)/pl.col(c).shift(1).over('company_id')).alias('r')).filter((pl.col('r').abs()>=200)|(pl.col('r').abs()<=1/200))
    print(c,x.height); print(x.select('company_id','reference_date',c,'r').head(12))
