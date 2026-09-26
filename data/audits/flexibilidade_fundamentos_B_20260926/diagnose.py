"""Distinguish four panel quarters from four operands known at a common cutoff."""
from pathlib import Path
import json,hashlib,subprocess
import polars as pl
from marketdata.analytics.knowledge_quarters import quarter_end
O=Path(__file__).resolve().parent;P=O.parent/'recuperacao_cobertura_B_20260926';ROOT=O.parents[2]
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    if not (O/'protected_before.json').exists():
        protected=[P/'painel_fundamentos.parquet',P/'validated_final/analytical_long.parquet',ROOT/'PAINEL_FUNDAMENTOS_MESTRADO_v4.xlsx']
        (O/'protected_before.json').write_text(json.dumps({str(p):sha(p) for p in protected},indent=2),encoding='utf8')
        (O/'git_initial.txt').write_text(subprocess.run(['git','status','--short'],capture_output=True,text=True,encoding='utf8').stdout,encoding='utf8')
    panel=pl.read_parquet(P/'painel_fundamentos.parquet');key=['company_id','reference_date'];out=[]
    for concept in ['revenue','ebit','net_income_total','net_income_owners','cfo','dda_income','ebitda','capex','fcf']:
        q=concept+'_quarter';t=concept+'_ttm'
        f=panel.select(key+['knowledge_date','liquidity_95',q,t]).rename({q:'quarter_0','knowledge_date':'cutoff_0'})
        for lag in (1,2,3):
            f=f.with_columns(pl.col('reference_date').map_elements(lambda d:quarter_end(d,-lag),return_dtype=pl.String).alias('wanted_date'))
            p=panel.select('company_id',pl.col('reference_date').alias('wanted_date'),pl.col(q).alias(f'quarter_{lag}'),pl.col('knowledge_date').alias(f'cutoff_{lag}'))
            f=f.join(p,on=['company_id','wanted_date'],how='left',validate='m:1').drop('wanted_date')
        f=f.filter(pl.col(t).is_null()&pl.all_horizontal(pl.col(f'quarter_{i}').is_not_null() for i in range(4)))
        f=f.with_columns(pl.lit(t).alias('variable'),pl.sum_horizontal(f'quarter_{i}' for i in range(4)).alias('sum_historical_panel_values'),pl.lit('Four values at their OWN cutoffs; not proof of compatibility at the current cutoff.').alias('interpretation')).drop(t)
        out.append(f)
    f=pl.concat(out,how='diagonal')
    metadata=pl.scan_parquet(P/'validated_final/analytical_long.parquet').filter(pl.col('variable').is_in(f['variable'].unique())).select(key+['variable','reasons','formula','observation_document']).collect()
    f=f.join(metadata,on=key+['variable'],validate='1:1')
    f.write_parquet(O/'four_panel_quarters_missing_ttm.parquet')
    f.with_columns(pl.col('reasons').list.join(';')).write_csv(O/'four_panel_quarters_missing_ttm.csv')
    summary=f.group_by('variable','reasons').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies'),pl.col('liquidity_95').eq(True).sum().alias('observations_95')).sort('observations',descending=True)
    summary.with_columns(pl.col('reasons').list.join(';')).write_csv(O/'four_quarter_reasons.csv')
    totals=f.group_by('variable').agg(pl.len().alias('observations'),pl.col('company_id').n_unique().alias('companies'),pl.col('liquidity_95').eq(True).sum().alias('observations_95')).sort('variable')
    totals.write_csv(O/'four_quarter_totals.csv');print(totals)
if __name__=='__main__':main()
