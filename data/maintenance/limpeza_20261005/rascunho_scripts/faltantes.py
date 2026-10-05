import pandas as pd, numpy as np, pyarrow.parquet as pq, os, re
os.chdir(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
pd.set_option('display.width',320); pd.set_option('display.max_rows',800); pd.set_option('display.max_columns',40); pd.set_option('display.max_colwidth',120)
S='C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/'
ipe=pd.read_pickle(S+'ipe.pkl'); ipe['cvm']=ipe.Codigo_CVM.str.zfill(6)
for cvm,kw in [('018414','conclui'),('018970','condi'),('023485','Conclus'),('017671','INCORPORA')]:
    g=ipe[(ipe.cvm==cvm)&ipe.Assunto.fillna('').str.contains(kw)]
    print(g[['Data_Referencia','Data_Entrega','Categoria','Assunto','Protocolo_Entrega']].head(6).to_string(index=False))
o=pq.read_table('data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet',columns=['company_id','name','formation_date','reference_date','ticker','included_main','primary_exclusion','assets','assets_prior_year_at_current_cutoff','revenue_ytd_same_doc','revenue_ytd_same_doc_prior_year','revenue_growth_pct','roa_pct','revenue_growth_months']).to_pandas()
o['formation_date']=pd.to_datetime(o.formation_date); o['reference_date']=pd.to_datetime(o.reference_date)
EV=[('BR_CVM_023485','2015-04-01','Cosan Logística: consolida ALL via Rumo Logística'),('BR_CVM_018414','2020-06-01','Ideiasnet/Padtec Holding: incorporação de ações da Padtec S.A.'),('BR_CVM_018970','2015-12-28','AES Tietê Energia (ex-Brasiliana): reorganização/cisão'),('BR_CVM_017671','2011-04-27','Telesp/Telefônica Brasil: incorporação de ações da Vivo Participações')]
allr=[]
for cid,d,rot in EV:
    d=pd.Timestamp(d)
    g=o[o.company_id==cid].sort_values('formation_date')
    for _,r in g.iterrows():
        R=r.reference_date; m=r.revenue_growth_months if pd.notna(r.revenue_growth_months) and r.revenue_growth_months>0 else R.month
        ini=(R+pd.Timedelta(days=1))-pd.DateOffset(months=int(round(m))); inic=ini-pd.DateOffset(years=1)
        c=bool(inic<d<=R); n=bool(R-pd.DateOffset(years=1)<d<=R)
        if c or n:
            allr.append(dict(company_id=cid,name=r['name'][:28],formation_date=r.formation_date.date(),reference_date=R.date(),cresc=c,nivel=n,included=r.included_main,excl=r.primary_exclusion,ativo=round(r.assets/1e6) if pd.notna(r.assets) else None,ativo12=round(r.assets_prior_year_at_current_cutoff/1e6) if pd.notna(r.assets_prior_year_at_current_cutoff) else None,rec=round(r.revenue_ytd_same_doc/1e6) if pd.notna(r.revenue_ytd_same_doc) else None,recc=round(r.revenue_ytd_same_doc_prior_year/1e6) if pd.notna(r.revenue_ytd_same_doc_prior_year) else None,g=round(r.revenue_growth_pct,1) if pd.notna(r.revenue_growth_pct) else None,roa=round(r.roa_pct,2) if pd.notna(r.roa_pct) else None,evento=rot,data=d.date()))
x=pd.DataFrame(allr)
print(x.drop(columns=['evento']).to_string(index=False))
x.to_csv(S+'faltantes.csv',index=False)
print(x.groupby('company_id').agg(n=('formation_date','size'),inc=('included','sum')))
