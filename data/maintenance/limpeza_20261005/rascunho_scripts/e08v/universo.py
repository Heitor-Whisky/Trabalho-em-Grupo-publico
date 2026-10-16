"""Verificador E08: completude do universo de saídas.
Para cada observação v9 com instrumento, compara o último pregão do ISIN na COTAHIST com a data de saída da janela."""
import polars as pl
from pathlib import Path
ROOT = Path('.')
OBS = ROOT / 'data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet'
COT = ROOT / 'data/research/cotahist_vista_v11_20261004/anos'
SCR = Path(__file__).parent

d = (pl.scan_parquet(OBS)
     .select(['company_id', 'formation_date', 'next_formation_date', 'ticker', 'isin', 'entry_3m', 'exit_3m',
              'entry_date', 'exit_date', 'return_status_3m', 'formation_eligible', 'primary_exclusion', 'exclusion_reasons'])
     .filter(pl.col('isin').is_not_null())
     .collect())
isins = d['isin'].unique().to_list()
cot = (pl.scan_parquet(str(COT / '*.parquet'))
       .filter(pl.col('isin').is_in(isins))
       .select(['date', 'isin', 'ticker', 'close_per_unit', 'quantity', 'dist_number', 'quote_factor'])
       .collect())
last = cot.group_by('isin').agg(pl.col('date').max().alias('last_trade'))
d = d.join(last, on='isin', how='left')
d = d.with_columns(
    pl.coalesce([pl.col('exit_date'), pl.col('exit_3m')]).dt.strftime('%Y-%m-%d').alias('exit_s'),
    pl.coalesce([pl.col('entry_date'), pl.col('entry_3m')]).dt.strftime('%Y-%m-%d').alias('entry_s'),
    pl.col('formation_date').dt.strftime('%Y-%m-%d').alias('form_s'),
    pl.col('next_formation_date').dt.strftime('%Y-%m-%d').alias('next_s'),
)
# saída antes do fim da janela: último pregão do ISIN antes da formação seguinte e depois da formação
flag = d.filter((pl.col('last_trade') < pl.col('next_s')) & (pl.col('last_trade') > pl.col('form_s')))
print('janelas com último pregão do ISIN dentro da janela:', flag.height)
print(flag.group_by('return_status_3m').len())
out = flag.select(['company_id', 'ticker', 'isin', 'form_s', 'next_s', 'entry_s', 'exit_s', 'last_trade', 'return_status_3m',
                   'formation_eligible', 'primary_exclusion'])
out.write_csv(SCR / 'universo_flag.csv')
print(out.filter(pl.col('return_status_3m') != 'adjusted_close_missing_at_endpoint'))
# também: ISIN sem nenhum pregão na COTAHIST
print('sem cotahist:', d.filter(pl.col('last_trade').is_null() & (pl.col('return_status_3m') != 'no_instrument')).height)
