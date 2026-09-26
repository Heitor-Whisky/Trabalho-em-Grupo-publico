"""Audit-only join keys preserve DMPL columns and unit dimensions."""
import polars as pl

def compare_statements(before,after):
    keys=['company_id','reference_date','statement_type','consolidated','account_code','equity_column','currency','scale']
    before=before.with_columns(pl.col('equity_column').fill_null(''))
    after=after.with_columns(pl.col('equity_column').fill_null(''))
    for f in (before,after):assert f.select(keys).unique().height==f.height
    a=before.select(*keys,pl.col('selected_value').alias('value_before'),pl.col('value_normalized').alias('reported_normalized_before'),
        pl.col('transformation').alias('reason_before'),pl.lit(True).alias('row_before'))
    b=after.select(*keys,pl.col('selected_value').alias('value_after'),pl.col('value_normalized').alias('reported_normalized_after'),
        pl.col('transformation').alias('reason_after'),'accounting_basis_evidence',pl.lit(True).alias('row_after'))
    return a.join(b,on=keys,how='full',coalesce=True,validate='1:1',nulls_equal=True).with_columns(
        (~pl.col('value_before').eq_missing(pl.col('value_after'))|pl.col('row_before').is_null()|pl.col('row_after').is_null()).alias('changed'),
        pl.when(pl.col('row_before').is_null()).then(pl.lit('dimension_previously_collapsed'))
        .when(pl.col('row_after').is_null()).then(pl.lit('dimension_removed'))
        .when(pl.col('value_before').eq_missing(pl.col('value_after'))).then(pl.lit('preserved'))
        .when(pl.col('value_after').is_null()).then(pl.lit('restricted'))
        .when(pl.col('value_before').is_null()).then(pl.lit('recovered'))
        .otherwise(pl.lit('projection_value_changed')).alias('change_kind'))
