from pathlib import Path
import polars as pl
O=Path(__file__).parent;P=O.parent/'recuperacao_cobertura_B_20260926';KEY=['company_id','reference_date','variable']
variables=[c+'_'+w for c in ['revenue','ebit','net_income_total','net_income_owners','cfo','dda_income','capex','fcf','ebitda'] for w in ['quarter','ttm']]
def gaps(path,value):
    f=pl.read_parquet(path).unpivot(on=variables,index=KEY[:2],variable_name='variable',value_name=value)
    valid=f.filter(pl.col(value).is_not_null()).group_by('company_id','variable').agg(pl.col('reference_date').min().alias('first'),pl.col('reference_date').max().alias('last'))
    return f.join(valid,on=['company_id','variable'],how='left').with_columns((pl.col(value).is_null()&(pl.col('reference_date')>pl.col('first'))&(pl.col('reference_date')<pl.col('last'))).fill_null(False).alias('gap_'+value)).drop('first','last')
def main():
    f=gaps(P/'painel_fundamentos.parquet','before').join(gaps(O/'painel_fundamentos.parquet','after'),on=KEY,validate='1:1')
    f=f.with_columns((pl.col('gap_after')&pl.col('before').is_not_null()).alias('new_restricted_gap'),
        (pl.col('gap_after')&~pl.col('gap_before')&pl.col('before').is_null()).alias('newly_bounded_old_absence'),
        (pl.col('gap_before')&pl.col('after').is_not_null()).alias('recovered_gap'),
        (pl.col('gap_before')&~pl.col('gap_after')&pl.col('after').is_null()).alias('no_longer_internal_still_missing'))
    f.write_parquet(O/'continuity_before_after.parquet',compression='zstd')
    assert f.select((pl.col('gap_before').sum()-pl.col('recovered_gap').sum()+pl.col('new_restricted_gap').sum()+pl.col('newly_bounded_old_absence').sum()-pl.col('no_longer_internal_still_missing').sum())==pl.col('gap_after').sum()).item()
    f.group_by('variable').agg(pl.col('gap_before').sum(),pl.col('gap_after').sum(),pl.col('recovered_gap').sum(),pl.col('new_restricted_gap').sum(),pl.col('newly_bounded_old_absence').sum(),pl.col('no_longer_internal_still_missing').sum()).sort('variable').write_csv(O/'continuity_before_after.csv')
    print(f.select(pl.sum(c) for c in ['gap_before','gap_after','recovered_gap','new_restricted_gap','newly_bounded_old_absence']))
if __name__=='__main__':main()
