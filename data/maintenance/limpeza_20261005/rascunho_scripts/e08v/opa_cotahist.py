"""Verificador E08: recalcula entrada/saída das 19 OPAs a partir da COTAHIST (por ISIN) e as marcas ex."""
import polars as pl
from pathlib import Path
ROOT = Path('.')
EV = ROOT / 'data/audits/revisao_v11_20261004/evidencias/E08_saidas_opa'
COT = ROOT / 'data/research/cotahist_vista_v11_20261004/anos'
SCR = Path(__file__).parent

opa = pl.read_csv(EV / 'opa_detalhe.csv', infer_schema_length=0)
jan = pl.read_csv(EV / 'janelas_saida.csv', infer_schema_length=0)
cot = pl.scan_parquet(str(COT / '*.parquet'))
# calendário de pregões do mercado
cal = cot.select('date').unique().sort('date').collect()['date'].to_list()


def first_after(d):
    return next(x for x in cal if x > d)


def first_on_or_after(d):
    return next((x for x in cal if x >= d), None)


rows = []
for r in opa.iter_rows(named=True):
    j = jan.filter((pl.col('company_id') == r['company_id']) & (pl.col('formation_date') == r['formation_date']))
    isin = j['isin'][0] if j.height else None
    tk = r['ticker']
    f = r['formation_date']
    # próxima formação trimestral
    y, m = int(f[:4]), int(f[5:7])
    nxt = {3: f'{y}-06-30', 6: f'{y}-09-30', 9: f'{y}-12-31', 12: f'{y+1}-03-31'}[m]
    entry = first_after(f)
    exit_ = first_on_or_after(nxt)
    q = cot.filter((pl.col('date') > f) & (pl.col('date') <= (exit_ or '2026-10-01')))
    q = q.filter(pl.col('isin') == isin) if isin and tk != 'GOLL54' else q.filter(pl.col('ticker') == tk)
    s = q.select(['date', 'ticker', 'isin', 'close_raw', 'close_per_unit', 'quote_factor', 'quantity', 'dist_number', 'bdi_code']).sort('date').collect()
    e = s.filter(pl.col('date') == entry)
    dn = s.with_columns(pl.col('dist_number').shift(1).alias('prev')).filter(pl.col('prev').is_not_null() & (pl.col('dist_number') != pl.col('prev')))
    marks = ';'.join(f"{a}:{b}->{c}" for a, b, c in dn.select(['date', 'prev', 'dist_number']).iter_rows())
    # fechamento no último pregão antes da formação (contexto)
    pre = cot.filter((pl.col('date') <= f) & ((pl.col('isin') == isin) if tk != 'GOLL54' else (pl.col('ticker') == tk))).sort('date').tail(1).select(['date', 'close_per_unit']).collect()
    rows.append(dict(ticker=tk, formation=f, isin=isin, entry_calc=entry, exit_calc=exit_, entry_coll=r['entry'], exit_coll=r['exit'],
                     entry_traded=e.height > 0,
                     entry_cpu=e['close_per_unit'][0] if e.height else None, entry_coll_px=float(r['entry_adjusted']),
                     qf=e['quote_factor'][0] if e.height else None, close_raw=e['close_raw'][0] if e.height else None,
                     last_trade=s['date'].max() if s.height else None, last_coll=r['ultimo_pregao'],
                     pre_date=pre['date'][0] if pre.height else None, pre_close=pre['close_per_unit'][0] if pre.height else None,
                     marks=marks, marks_coll=r['marcas_ex_cotahist'], isins_in_window=','.join(sorted(set(s['isin'].to_list())))))
out = pl.DataFrame(rows)
out.write_csv(SCR / 'opa_cotahist.csv')
pl.Config.set_tbl_cols(30); pl.Config.set_tbl_rows(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
print(out.select(['ticker', 'formation', 'entry_calc', 'entry_coll', 'exit_calc', 'exit_coll', 'entry_traded', 'entry_cpu', 'entry_coll_px', 'qf', 'close_raw']))
print(out.select(['ticker', 'last_trade', 'last_coll', 'pre_date', 'pre_close', 'marks', 'marks_coll', 'isins_in_window']))
