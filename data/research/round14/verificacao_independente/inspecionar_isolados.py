import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, 'data/research/round14')
import reavaliar_60 as R
from marketdata.services.universe_review import SAME_SECURITY_BDI, isolated_prints

pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(200)
O = Path('data/research/round14')
sel = pl.read_parquet(R.SELECTION)
sheet = R.load_sheet(set(sel['company_id'].to_list()))
parts = [pl.read_parquet(p) for p in sorted((O / 'cotahist/anos').glob('*.parquet'))]
q = (pl.concat(parts, how='diagonal_relaxed').filter(pl.col('market_type_code').cast(pl.String).str.zfill(3) == '010')
     .select('ticker', 'isin', pl.col('date').str.slice(0, 10).str.to_date().alias('date'), pl.col('bdi_code').cast(pl.String).alias('bdi'),
             pl.col('close_per_unit').alias('close'), 'trades_count', 'volume'))
kq = R.inside(R.keyed(q, sheet), sheet)
same = kq.filter(pl.col('bdi').is_in(list(SAME_SECURITY_BDI)))
odd = isolated_prints(same.select('company_id', 'ticker', 'isin', 'date', 'close'), keys=('company_id', 'ticker', 'isin'))
odd = odd.join(kq.filter(~pl.col('inside')).select('company_id', 'ticker', 'isin', 'date').unique(), on=['company_id', 'ticker', 'isin', 'date'], how='semi')
print(odd)
for r in odd.iter_rows(named=True):
    k = same.filter((pl.col('ticker') == r['ticker']) & (pl.col('isin') == r['isin'])).sort('date')
    i = k['date'].to_list().index(r['date'])
    print(k[max(0, i - 3): i + 4].select('ticker', 'date', 'bdi', 'close', 'trades_count', 'volume', 'inside'))
# BDI 58 quotes of the 60: are they the same security (price continuity with the neighbouring BDI 02 quotes)?
b58 = kq.filter((pl.col('bdi') == '58') & ~pl.col('inside'))
print(b58.group_by('company_id', 'ticker').agg(pl.len(), pl.col('date').min().alias('de'), pl.col('date').max().alias('ate'),
                                              pl.col('close').median().alias('preco_mediano')).sort('company_id'))
