import pandas as pd, numpy as np, pyarrow.parquet as pq, os
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_columns',40)
t=pd.read_csv('data/audits/revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/triagem_saltos_ativo.csv',parse_dates=['ref_anterior','reference_date'])
o=pq.read_table('data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet',columns=['company_id','name','formation_date','reference_date','ticker','included_main','primary_exclusion','assets','assets_prior_year_at_current_cutoff','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_growth_pct','roa_pct','ln_assets','revenue_growth_months']).to_pandas()
o['formation_date']=pd.to_datetime(o.formation_date); o['reference_date']=pd.to_datetime(o.reference_date)
nc=t[~t.coberto_por_evento_curado].copy(); nc['abs']=nc.dln.abs()
# para cada salto, formações incluídas cuja janela (cresc ou nivel) contém a data do salto (ref)
out=[]
for _,s in nc.iterrows():
    g=o[(o.company_id==s.company_id)]
    for _,r in g.iterrows():
        R=r.reference_date; d=s.reference_date  # salto ocorre em (ref_anterior, reference_date]; usar a ref do salto como proxy
        inic=pd.Timestamp(R.year-1,1,1)
        c=(inic< s.ref_anterior + pd.Timedelta(days=1) <=R)  # evento entre ref_anterior e ref
        n=(R-pd.DateOffset(years=1) < s.reference_date <= R) or (R-pd.DateOffset(years=1) < s.ref_anterior + pd.Timedelta(days=1) <= R)
        if (c or n) and r.included_main:
            out.append(dict(company_id=s.company_id,salto_ref=s.reference_date.date(),dln=s.dln,formation=r.formation_date.date(),R=R.date(),c=c,n=n))
x=pd.DataFrame(out)
x['name']=x.company_id.map(o.groupby('company_id').name.last())
res=x.groupby(['company_id','name','salto_ref','dln']).size().rename('linhas_incluidas_alcancadas').reset_index()
res['abs']=res.dln.abs()
res=res.sort_values('abs',ascending=False)
print(len(res), res.linhas_incluidas_alcancadas.sum())
print(res.head(60).to_string(index=False))
res.to_csv(r'C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad\saltos_incl.csv',index=False)
