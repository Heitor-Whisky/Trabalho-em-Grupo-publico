import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, 'data/research/round14')
import reavaliar_60 as R

O = Path('data/research/round14')
sel = pl.read_parquet(R.SELECTION)
included = sel.filter(pl.col('included'))['company_id'].to_list()
sheet = R.load_sheet(set(sel['company_id'].to_list()))
parts = [pl.read_parquet(p) for p in sorted((O / 'cotahist/anos').glob('*.parquet'))]
q = (pl.concat(parts, how='diagonal_relaxed').filter(pl.col('market_type_code').cast(pl.String).str.zfill(3) == '010')
     .select('ticker', 'isin', pl.col('date').str.slice(0, 10).str.to_date().alias('date'), pl.col('bdi_code').cast(pl.String).alias('bdi'),
             pl.col('close_per_unit').alias('close'), 'trades_count', 'volume'))
kq = R.inside(R.keyed(q, sheet), sheet).filter(pl.col('company_id').is_in(included) & (pl.col('bdi') != '02'))
print('todos os anos (2010-2026):')
print(kq.group_by('bdi', 'inside').agg(pl.len(), pl.col('company_id').n_unique().alias('companhias')).sort('bdi', 'inside'))
core = kq.filter(pl.col('date').dt.year().is_between(2011, 2025))
print('2011-2025, dentro das janelas:')
print(core.filter(pl.col('inside')).group_by('bdi').agg(pl.len(), pl.col('company_id').n_unique().alias('companhias'),
                                                         pl.col('ticker').unique().sort().str.join(' ').alias('tickers')).sort('bdi'))
