"""Lossless candidates plus conservative analytical values, independent of tickers."""
import duckdb
import polars as pl

KEY = ['company_id', 'cd_cvm', 'cnpj', 'document_id', 'document_type', 'period_type',
       'reference_date', 'filing_version', 'statement_type', 'consolidated',
       'account_code', 'start_date', 'end_date', 'exercise_order', 'equity_column', 'currency', 'scale']


class AccountingTreatment:
    def transform(self, df, _partitioned=False):
        """Call after the version/knowledge cut. No inferred quarterly subtraction."""
        if df.is_empty():
            return {'canonical': df, 'lineage': df, 'restrictions': df}
        defaults = {k: pl.String for k in KEY + ['source_file', 'source_sha256', 'account_name', 'fixed_account', 'filing_date', 'source_csv', 'value_original_text']}
        defaults.update(filing_version=pl.Int32, consolidated=pl.Boolean, source_row=pl.Int64)
        for name, dtype in defaults.items():
            if name not in df.columns:
                df = df.with_columns(pl.lit(None, dtype=dtype).alias(name))
        if 'value' in df.columns:
            df = df.with_columns(pl.coalesce('value_original_text', pl.col('value').cast(pl.String)).alias('value_original_text'))
        if len(df) > 100_000 and not _partitioned:
            # Hash the complete analytical key, so no duplicate/conflict can cross
            # a memory batch. Hash buckets only partition work, never identify rows.
            chunks = df.with_columns((pl.struct(KEY).hash(seed=0) % 32).alias('_bucket')).partition_by('_bucket')
            results = [self.transform(chunk.drop('_bucket'), _partitioned=True) for chunk in chunks]
            return {key: pl.concat([r[key] for r in results], how='vertical_relaxed') for key in results[0]}
        with duckdb.connect(config={'memory_limit': '1GB', 'threads': 2}) as con:
            con.register('raw', df.to_arrow())
            packed = ','.join(f'{k}:={k}' for k in KEY)
            con.sql(f'''SELECT *, sha256(to_json(struct_pack({packed}))) AS canonical_id,
                try_cast(value_original_text AS DECIMAL(38,10)) AS numeric_original FROM raw''').create_view('tagged')
            # Aggregate scalar attributes only, keeping large origin lists in a separate table.
            grouped = con.sql('''SELECT canonical_id, ''' + ','.join(KEY) + ''', count(*) AS origin_count,
                count(DISTINCT numeric_original) AS numeric_choices,
                count(*) FILTER (WHERE numeric_original IS NULL) AS missing_values,
                count(DISTINCT coalesce(account_name,'<NULL>')) AS name_choices,
                count(DISTINCT coalesce(fixed_account,'<NULL>')) AS fixed_choices,
                count(DISTINCT coalesce(filing_date,'<NULL>')) AS date_choices,
                min(numeric_original) AS _candidate,
                CASE WHEN count(DISTINCT value_original_text)=1 THEN min(value_original_text) END AS value_original_text,
                CASE WHEN count(DISTINCT coalesce(account_name,'<NULL>'))=1 THEN min(account_name) END AS account_name,
                CASE WHEN count(DISTINCT coalesce(filing_date,'<NULL>'))=1 THEN min(filing_date) END AS filing_date,
                min(source_sha256) AS source_sha256, min(source_file) AS source_file,
                CASE WHEN count(*)=1 THEN min(source_csv) END AS source_csv,
                CASE WHEN count(*)=1 THEN min(source_row) END AS source_row
                FROM tagged GROUP BY ALL''').pl()
            lineage = con.sql('SELECT canonical_id,source_file,source_csv,source_row,source_sha256,value_original_text FROM tagged').pl()
        status = (pl.when((pl.col('numeric_choices') > 1) | ((pl.col('missing_values') > 0) & (pl.col('numeric_choices') > 0))).then(pl.lit('value_conflict'))
                  .when((pl.col('name_choices') > 1) | (pl.col('fixed_choices') > 1) | (pl.col('date_choices') > 1)).then(pl.lit('metadata_ambiguity'))
                  .when(pl.col('missing_values') > 0).then(pl.lit('missing_value'))
                  .when(~pl.col('currency').fill_null('').is_in(['REAL', 'BRL']) | ~pl.col('scale').fill_null('').is_in(['MIL', 'UNIDADE'])).then(pl.lit('unsupported_unit'))
                  .otherwise(pl.lit('available')))
        grouped = grouped.with_columns(status.alias('quality_status'))
        grouped = grouped.with_columns(
            pl.when(pl.col('quality_status') == 'available').then(pl.col('_candidate')).otherwise(None).alias('value_original_canonical'),
            pl.when(pl.col('quality_status') == 'available').then(pl.col('_candidate') * pl.when(pl.col('scale') == 'MIL').then(1000).otherwise(1)).otherwise(None).alias('analytic_value'),
            pl.lit('BRL').alias('analytic_unit'),
            (pl.col('end_date').str.to_date(strict=False) - pl.col('start_date').str.to_date(strict=False)).dt.total_days().alias('period_days'))
        grouped = grouped.with_columns(
            pl.when(pl.col('statement_type').is_in(['BPA', 'BPP'])).then(pl.lit('stock_position'))
            .when(pl.col('start_date').is_null() | pl.col('end_date').is_null()).then(pl.lit('unknown_duration'))
            .when(pl.col('period_days').is_between(80, 100)).then(pl.lit('reported_three_month_flow'))
            .when(pl.col('period_days') > 100).then(pl.lit('reported_accumulated_flow'))
            .otherwise(pl.lit('irregular_flow')).alias('flow_basis'))
        canonical = grouped.drop('_candidate')
        restricted = canonical.filter(pl.col('quality_status') != 'available')
        return {'canonical': canonical, 'lineage': lineage, 'restrictions': restricted}


def price_policy(df, policy):
    """Policy affects research eligibility only; identity and dates are immutable."""
    allowed = [k for k, v in policy['bdi'].items() if v['decision'] == 'allow']
    return df.with_columns(
        pl.when(~pl.col('market_type_code').is_in(policy['markets'])).then(pl.lit('market_outside_policy'))
        .when(~pl.col('bdi_code').is_in(allowed)).then(pl.lit('bdi_outside_policy'))
        .otherwise(pl.lit('eligible_category')).alias('research_price_status'))
