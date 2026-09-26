from pathlib import Path
import json
import polars as pl
O=Path(__file__).parent;P=O.parent/'recuperacao_cobertura_B_20260926';K=['company_id','reference_date']
new=pl.read_parquet(O/'pilot_v4/analytical_wide.parquet')
old=pl.read_parquet(P/'painel_fundamentos.parquet').join(new.select(K),on=K,how='semi')
assert new.height==old.height and not new.select(K).is_duplicated().any()
checks=[]
for suffix in ['quarter','ttm']:
    for kind,dda in [('ebitda','dda_income'),('ebitda_estimated','dda_estimated')]:
        a=f'{kind}_{suffix}';b=f'{dda}_{suffix}';c=f'ebit_{suffix}'
        bad=new.filter(pl.col(a).is_not_null()&(pl.col(b).is_null()|pl.col(c).is_null()|((pl.col(a)-pl.col(b)-pl.col(c)).abs()>.01)))
        assert not bad.height,(a,bad)
        checks.append({'check':a,'failures':bad.height})
gpa=new.filter((pl.col('company_id')=='BR_CVM_014826')&(pl.col('reference_date')=='2023-09-30'))
assert gpa.height==1 and gpa['revenue_ttm_yoy'].null_count()==1
rows=[]
for v in ['revenue_ttm','ebit_ttm','net_income_total_ttm','dda_income_ttm','ebitda_ttm','ebitda_estimated_ttm','capex_ttm','fcf_ttm','roic_research']:
    rows.append({'variable':v,'before':old[v].count() if v in old.columns else None,'after':new[v].count()})
pl.DataFrame(rows).write_csv(O/'pilot_coverage.csv')
(O/'pilot_validation.json').write_text(json.dumps({'companies':new['company_id'].n_unique(),'observations':new.height,'checks':checks,'GPA_material_conflict_preserved':True,'coverage':rows},indent=2),'utf8')
print(rows,flush=True)
