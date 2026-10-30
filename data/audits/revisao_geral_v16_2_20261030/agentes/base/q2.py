import json,sys
import pandas as pd,numpy as np
sys.stdout.reconfigure(encoding='utf8')
pd.set_option('display.width',220,'display.max_columns',60,'display.max_rows',300,'display.max_colwidth',90)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
B=R+r"\data\exports\mestrado_didatico_v16_2_20261030"
b=pd.read_parquet(B+r"\base_principal.parquet")
print([c for c in b.columns if any(k in c for k in ('market','share','capital','beta','mom','ff3','capm','bench','quant','equity','parent','control','minor'))])
F=['roa_pct','equity_assets_pct','ln_assets','cfo_assets_pct','revenue_growth_pct','debt_assets_pct','cash_assets_pct','asset_turnover','ln_me','bm','mom_pct','beta_capm']
print('--- admiss per feature')
rows=[]
for n in F:
    fin=np.isfinite(pd.to_numeric(b[n],errors='coerce'))
    kn=b[n+'_known_at_signal'].eq(True); co=b[n+'_components_consistent'].eq(True); mi=b[n+'_mixed_scope'].eq(True)
    w=n+'_winsor'; 
    rows.append(dict(f=n,fin=int(fin.sum()),notknown=int((fin&~kn).sum()),incons=int((fin&~co).sum()),mixed=int((fin&mi).sum()),adm_col=(n+'_admissible') in b, wfin=int(b[w].notna().sum()) if w in b else None, adm=int((fin&kn&co&~mi).sum())))
print(pd.DataFrame(rows).to_string())
sets={'basico':F[:3],'ampliado':F[:6],'opcional':F[:8],'mercado':F[:6]+F[8:]}
for s,ns in sets.items():
    ok=pd.Series(True,index=b.index)
    for n in ns:
        ok&=np.isfinite(pd.to_numeric(b[n],errors='coerce'))&b[n+'_known_at_signal'].eq(True)&b[n+'_components_consistent'].eq(True)&~b[n+'_mixed_scope'].eq(True)
    print(s,int(ok.sum()),'diff',int((ok!=b['complete_'+s]).sum()))
print('--- sect'); print(b.groupby('macro_sector').agg(n=('company_id','size'),c=('company_id','nunique')))
print(b[b.sector.str.contains('Banc|Interm|Segur|Financ|Sec|Arrend',case=False,na=False)].groupby('sector').agg(n=('company_id','size'),c=('company_id','nunique')))
print('--- recompute')
assets=b.assets; av=b.assets_average
chk={'cfo':(b.cfo_assets_ttm, b.cfo_ttm/av),'turn':(b.asset_turnover_ttm,b.revenue_ttm/av),'roa':(b.roa_ttm,b.net_income_total_ttm/av),
     'growth':(b.revenue_ytd_yoy_same_doc,b.revenue_ytd_same_doc/b.revenue_ytd_same_doc_prior_year-1),'avg':(av,(assets+b.assets_prior_year_at_current_cutoff)/2)}
for k,(x,e) in chk.items():
    x=pd.to_numeric(x,errors='coerce');e=pd.to_numeric(e,errors='coerce')
    bo=np.isfinite(x)&np.isfinite(e)
    d=(x-e).abs()>1e-6*(1+e.abs())
    print(k,'x fin',int(np.isfinite(x).sum()),'e fin',int(np.isfinite(e).sum()),'both',int(bo.sum()),'diff',int((bo&d).sum()),'x only',int((np.isfinite(x)&~np.isfinite(e)).sum()),'e only',int((~np.isfinite(x)&np.isfinite(e)).sum()))
print(b[['assets','market_value','equity_total','ln_assets','ln_me','bm','bm_winsor','roa_pct','cfo_assets_pct','revenue_growth_pct','debt_assets_pct','mom_pct','beta_capm','return_future_pct','statement_age_days']].describe(percentiles=[.01,.5,.99]).T.to_string())
print('prior rev<=0 w growth', int(((b.revenue_ytd_same_doc_prior_year<=0)&b.revenue_ytd_yoy_same_doc.notna()).sum()), 'rev<0 cur', int((b.revenue_ytd_same_doc<0).sum()))
print('irregular',b.revenue_growth_period_irregular.sum(),'small',b.revenue_growth_small_base.sum(),'same_statement',b.same_statement_as_previous_date.sum(),'zero',b.revenue_current_zero.sum())
print(b[b.revenue_growth_period_irregular][['company_id','name','formation_date','reference_date','revenue_growth_months','revenue_growth_comparative_months','revenue_growth_expected_months','revenue_growth_pct','revenue_growth_pct_winsor','roa_pct','roa_pct_winsor','cfo_assets_pct','cfo_assets_pct_winsor','complete_ampliado','complete_basico']].to_string())
print('--- timing')
fd=pd.to_datetime(b.formation_date)
for c in ['market_value_date','mom_end_date','knowledge_date','window_end','entry_date','exit_date','target_date','next_formation_date','reference_date']:
    if c in b:
        x=pd.to_datetime(b[c]);dd=(x-fd).dt.days
        print(c,dd.describe()[['min','50%','max']].to_dict(),'null',int(x.isna().sum()))
print('avail>formation among finite');
for n in F:
    a=pd.to_datetime(b[n+'_available_from']);print(n,int((a>fd).sum()),'null',int(a.isna().sum()))
print(b.groupby(fd.dt.month).statement_age_days.describe()[['min','50%','max']])
print('age by month and date 2019'); 
print('exit_roll',b.exit_roll_sessions.value_counts().to_dict(),'entry_roll',b.entry_roll_sessions.value_counts().to_dict())
print(json.dumps({c['checagem']:(c['situacao']) for g in json.load(open(B+r"\qualidade\qualidade.json",encoding='utf8'))['checagens'].values() for c in g},ensure_ascii=False))
