import sys
from pathlib import Path
import polars as pl
sys.path.insert(0, 'data/research/round14')
import reavaliar_60 as R
from marketdata.services.universe_review import SAME_SECURITY_BDI, isolated_prints

pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(60); pl.Config.set_tbl_width_chars(250)
O = Path('data/research/round14')
t = pl.read_csv(O / 'reavaliacao_60.csv')
print(t.with_columns(pl.col('name').str.slice(0,22)).select('company_id', 'name', 'classe', 'decisao', 'fora_das_janelas', 'bdi_05', 'bdi_06', 'bdi_07', 'bdi_08', 'bdi_58',
               'pregoes_isolados_descartados', 'primeira_fora', 'ultima_fora', 'tickers_fora', 'datas_elegiveis', 'linhas_estimadas',
               'primeira_data', 'ultima_data').write_csv())

sel = pl.read_parquet(R.SELECTION)
ids = sel['company_id'].to_list()
sheet = R.load_sheet(set(ids))
parts = [pl.read_parquet(p) for p in sorted((O / 'cotahist/anos').glob('*.parquet'))]
q = (pl.concat(parts, how='diagonal_relaxed').filter(pl.col('market_type_code').cast(pl.String).str.zfill(3) == '010')
     .select('ticker', 'isin', pl.col('date').str.slice(0, 10).str.to_date().alias('date'), pl.col('bdi_code').cast(pl.String).alias('bdi'),
             pl.col('close_per_unit').alias('close'), 'trades_count', 'volume', 'source_line'))
kq = R.inside(R.keyed(q, sheet), sheet)
core = kq.filter(pl.col('date').dt.year().is_between(2011, 2025))
w02 = R.windows_by_company(core, ['02'])
rows = sheet.select('company_id', 'ticker', 'isin', pl.col('primeiro_pregao').alias('start'), pl.col('ultimo_pregao').alias('end'), 'dias_negociados_janela')
miss = rows.join(w02.select('company_id', 'ticker', 'isin', 'start', 'end'), on=['company_id', 'ticker', 'isin', 'start', 'end'], how='anti')
print('janelas da aba não reproduzidas'); print(miss)
for r in miss.iter_rows(named=True):
    print(w02.filter((pl.col('ticker') == r['ticker']) & (pl.col('isin') == r['isin'])))
    x = core.filter((pl.col('ticker') == r['ticker']) & (pl.col('isin') == r['isin'])).group_by('bdi').agg(pl.len(), pl.col('date').min(), pl.col('date').max())
    print(x)
extra = w02.join(rows, on=['company_id', 'ticker', 'isin', 'start', 'end'], how='anti')
print('janelas BDI 02 sem linha na aba'); print(extra)

same = kq.filter(pl.col('bdi').is_in(list(SAME_SECURITY_BDI)))
odd = isolated_prints(same.select('company_id', 'ticker', 'isin', 'date', 'close'), keys=('company_id', 'ticker', 'isin'))
odd = odd.join(kq.filter(~pl.col('inside')).select('company_id', 'ticker', 'isin', 'date').unique(), on=['company_id', 'ticker', 'isin', 'date'], how='semi')
print('pregões isolados descartados'); print(odd.join(kq.select('company_id', 'ticker', 'isin', 'date', 'bdi', 'trades_count', 'volume'), on=['company_id', 'ticker', 'isin', 'date']))
for r in odd.iter_rows(named=True):
    k = same.filter((pl.col('ticker') == r['ticker']) & (pl.col('isin') == r['isin'])).sort('date')
    i = k['date'].to_list().index(r['date'])
    print(k[max(0, i - 3): i + 4].select('ticker', 'date', 'bdi', 'close', 'trades_count', 'volume', 'inside'))

