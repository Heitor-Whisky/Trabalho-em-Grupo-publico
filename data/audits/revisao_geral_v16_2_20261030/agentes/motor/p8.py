import polars as pl, json, sys, statistics
sys.stdout.reconfigure(encoding='utf-8')
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(60); pl.Config.set_tbl_width_chars(190)
R="C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo"
p=R+"/data/audits/v16_2_20261030/pit/reintegrado/analytical_long.parquet"
f=pl.read_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/aceitas_flags.parquet')
sel=f.filter('conflict').select('company_id','reference_date','variable')
out=[]
rows=pl.scan_parquet(p).join(sel.lazy(),on=['company_id','reference_date','variable']).select('company_id','reference_date','variable','value','calculation_json').collect(engine='streaming')
for r in rows.iter_rows(named=True):
    c=json.loads(r['calculation_json']); n=c.get('original_route',c)
    while isinstance(n,dict) and 'selected_route' not in n:
        i=n.get('inputs')
        if isinstance(i,list) and i:n=i[0]
        else:break
    q=n.get('quarter_sum_route',{}).get('value');a=n.get('accumulated_route',{}).get('value')
    q=float(q) if q else None;a=float(a) if a else None
    rel=abs(q-a)/max(abs(q),abs(a),1) if q is not None and a is not None else None
    out.append({**{k:r[k] for k in('company_id','reference_date','variable','value')},'q':q,'acc':a,'rel':rel,'igual_q':q is not None and abs(r['value']-q)<1})
d=pl.DataFrame(out); d.write_parquet('C:/Users/hcarr/AppData/Local/Temp/claude/revisao_motor/conflitos.parquet')
print(d.height,d['company_id'].n_unique(),'valor=q',d['igual_q'].sum())
print(d.group_by('variable').agg(pl.len(),pl.col('rel').median().alias('med'),pl.col('rel').quantile(.9).alias('p90'),(pl.col('rel')>.05).sum().alias('gt5'),(pl.col('rel')>.2).sum().alias('gt20')))
print(d.filter(pl.col('reference_date')>='2012-01-01').sort('rel',descending=True).head(10))
# presenca na formacao
b=pl.scan_parquet(R+"/data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet")
print(b.collect_schema().names()[:40])
