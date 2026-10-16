import sys; sys.dont_write_bytecode=True
import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
R = pd.read_csv('recalc_todas_linhas.csv', parse_dates=['formation_date','reference_date','d'])
v = pd.read_csv('contabil_eventos.csv', parse_dates=['reference_date'])
R = R[R.cresc | R.nivel]
g = v.set_index(['company_id','reference_date'])
out=[]
for _, r in R.iterrows():
    ref = r.reference_date; k = ref - pd.DateOffset(years=1)
    cur = g.loc[(r.company_id, ref), 'revenue_ytd_same_doc'] if (r.company_id, ref) in g.index else np.nan
    comp = g.loc[(r.company_id, ref), 'revenue_ytd_same_doc_prior_year'] if (r.company_id, ref) in g.index else np.nan
    orig = g.loc[(r.company_id, k), 'revenue_ytd_same_doc'] if (r.company_id, k) in g.index else np.nan
    out.append(dict(ev=r.evento_id, cid=r.company_id, fd=r.formation_date.date(), ref=ref.date(), c=r.cresc, n=r.nivel, inc=r.included,
                    cur=round(cur/1e6,1) if pd.notna(cur) else None, comp=round(comp/1e6,1) if pd.notna(comp) else None,
                    orig=round(orig/1e6,1) if pd.notna(orig) else None, razao=round(comp/orig,4) if pd.notna(comp) and pd.notna(orig) and orig else None,
                    cresc_pct=round(cur/comp-1,3) if pd.notna(cur) and pd.notna(comp) and comp else None))
o = pd.DataFrame(out)
o.to_csv('repres.csv', index=False)
x = o[o.c & o.razao.notna() & ((o.razao-1).abs()>0.02)]
print('linhas com crescimento e comparativo reapresentado (>2%):', len(x)); print(x.to_string())
print('linhas com crescimento sem razão calculável:', int((o.c & o.razao.isna()).sum()))
print(o[o.c & o.razao.isna()].to_string())
for e in ['E13b-OIBR-2014','E13b-OIBR-2022a','E13b-PCAR-2023','E13b-PCAR-2019a','E13b-UNIP-2013','E13b-TIET-2015','E13b-AZEV-2025a','E13b-MATD-2024','E13b-MMXM-2014']:
    print(o[o.ev==e].to_string())
