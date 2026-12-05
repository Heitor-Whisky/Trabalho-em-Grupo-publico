"""Extrato só de leitura: contas 3.01 (com 3.02 e 3.03) da DRE das companhias 011207 e 022012 nas entradas da rodada3, nos dois escopos.
Uso: python -I contas.py <pasta da rodada (C:/motor_execucoes/vivo_rodada3)> <csv de saída>. Lê também a versão reapresentada das entradas."""
import sys
from pathlib import Path
import polars as pl
RUN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
JAN = {'BR_CVM_011207': ('2011-12-31', '2014-12-31'), 'BR_CVM_022012': ('2012-06-30', '2019-12-31')}
partes = []
for vista, nome in (('pit', 'current_candidate_accounts_v17.parquet'), ('reapresentada', 'current_candidate_accounts_v17_reapresentado.parquet')):
    a = (pl.scan_parquet(RUN / 'insumos' / nome)
         .filter((pl.col('statement_type') == 'DRE') & pl.col('account_code').is_in(['3.01', '3.02', '3.03']) & pl.col('company_id').is_in(list(JAN)))
         .select('company_id', 'consolidated', 'document_type', pl.col('reference_date').cast(pl.String).str.slice(0, 10), 'filing_version', pl.col('document_id').cast(pl.String),
                 pl.col('filing_date').cast(pl.String).str.slice(0, 10), 'exercise_order', pl.col('start_date').cast(pl.String).str.slice(0, 10), pl.col('end_date').cast(pl.String).str.slice(0, 10),
                 'account_code', 'account_name', pl.col('analytic_value').cast(pl.Float64), 'canonical_id').collect())
    partes.append(a.with_columns(pl.lit(vista).alias('vista_das_entradas')))
a = pl.concat(partes)
a = a.filter(pl.struct('company_id', 'end_date').map_elements(lambda s: JAN[s['company_id']][0] <= s['end_date'] <= JAN[s['company_id']][1], return_dtype=pl.Boolean))
a = a.sort('vista_das_entradas', 'company_id', 'consolidated', 'reference_date', 'filing_version', 'document_id', 'exercise_order', 'start_date', 'account_code')
a.write_csv(OUT)
print(a.height, a.group_by('vista_das_entradas', 'company_id', 'consolidated').len().sort('company_id'))
