import json, sys
from decimal import Decimal as Dd, getcontext
import pandas as pd, polars as pl, pyarrow.parquet as pq
getcontext().prec = 40
sys.path.insert(0, '.')
from marketdata.services.formation_panel import apply_return_corrections, load_return_corrections

T = 'data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas'
cols = ['date', 'ticker', 'bdi_code', 'share_spec', 'close_raw', 'quantity', 'dist_number']
c = pd.concat([pd.read_parquet(f'data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{y}.parquet', columns=cols) for y in (2013, 2014)])
c = c[c.bdi_code == '02']
def px(t, d):
    r = c[(c.ticker == t) & (c.date.astype(str) == d)]
    assert len(r) == 1, (t, d, len(r))
    return Dd(str(r.close_raw.iloc[0])), int(r.quantity.iloc[0])

out = {}
# BRKM3 2013-12-31: 2014-01-02 -> 2014-03-31, sem provento
e, ve = px('BRKM3', '2014-01-02'); x, vx = px('BRKM3', '2014-03-31')
out['BR_CVM_004820|2013-12-31'] = dict(b3=x / e - 1, doc=x / e - 1, entry=str(e), exit=str(x), ve=ve, vx=vx)
# BRKM3 2014-03-31: 2014-04-01 -> 2014-06-30, dividendo 0,606188802 ex 2014-04-10 (pré-ex 2014-04-09)
D = Dd('0.606188802'); e, ve = px('BRKM3', '2014-04-01'); x, vx = px('BRKM3', '2014-06-30'); p, _ = px('BRKM3', '2014-04-09')
out['BR_CVM_004820|2014-03-31'] = dict(b3=x / e * p / (p - D) - 1, doc=(x + D) / e - 1, entry=str(e), exit=str(x), pre=str(p), ve=ve, vx=vx)
# CLSC4 2013-09-30: 2013-10-01 -> 2014-01-02, JCP 1,32440517 ex 2014-01-02 (pré-ex 2013-12-30)
D = Dd('1.32440517'); e, ve = px('CLSC4', '2013-10-01'); x, vx = px('CLSC4', '2014-01-02'); p, _ = px('CLSC4', '2013-12-30')
out['BR_CVM_002461|2013-09-30'] = dict(b3=x / e * p / (p - D) - 1, doc=(x + D) / e - 1, entry=str(e), exit=str(x), pre=str(p), ve=ve, vx=vx)

# Yahoo
y = pq.read_table('data/research/precos_yahoo_v11_20261004/precos.parquet', filters=[('provider_symbol', 'in', ['BRKM3.SA', 'CLSC4.SA'])]).to_pandas()
y['date'] = y.date.astype(str)
def ya(s, d):
    return float(y[(y.provider_symbol == s) & (y.date == d)].adjusted_close.iloc[0])
yr = {'BR_CVM_004820|2013-12-31': ya('BRKM3.SA', '2014-03-31') / ya('BRKM3.SA', '2014-01-02') - 1,
      'BR_CVM_004820|2014-03-31': ya('BRKM3.SA', '2014-06-30') / ya('BRKM3.SA', '2014-04-01') - 1,
      'BR_CVM_002461|2013-09-30': ya('CLSC4.SA', '2014-01-02') / ya('CLSC4.SA', '2013-10-01') - 1}

# Série B3
s = pq.read_table('data/research/serie_b3_20261002/series_b3.parquet', filters=[('provider_symbol', 'in', ['BRKM3.B3', 'CLSC4.B3'])]).to_pandas()
s['date'] = s.date.astype(str)
def sb(sym, d):
    r = s[(s.provider_symbol == sym) & (s.date == d)]
    return float(r.adjusted_close.iloc[0]), int(r.adjustment_segment.iloc[0]), float(r.volume.iloc[0])

cc = pd.read_csv(f'{T}/correcoes.csv')
cp = pd.read_parquet(f'{T}/correcoes.parquet')
print('csv == parquet:', cc.astype(str).reset_index(drop=True).equals(cp[cc.columns].astype(str).reset_index(drop=True)))
for _, r in cc.iterrows():
    k = f'{r.company_id}|{r.formation_date}'
    sym = r.provider_symbol.replace('.SA', '.B3')
    (ea, es, ev), (xa, xs, xv) = sb(sym, r.entry), sb(sym, r.exit)
    o = out[k]
    print(k, r.provider_symbol, r.entry, r.exit)
    print('  meu b3 %.10f  doc %.10f  yahoo %.10f  csv %.10f  dif(meu-csv) %.2e' % (float(o['b3']), float(o['doc']), yr[k], r['return'], float(o['b3']) - r['return']))
    print('  série: adj %.12f %.12f (csv %.12f %.12f) seg %d %d (csv %d %d) vol %d %d (csv %d %d) cotahist vol %d %d; ret série %.12f' % (
        ea, xa, r.entry_adjusted, r.exit_adjusted, es, xs, r.entry_segment, r.exit_segment, ev, xv, r.entry_volume, r.exit_volume, o['ve'], o['vx'], xa / ea - 1))
    out[k]['yahoo'] = yr[k]
    out[k]['csv'] = r['return']

# Aplicação na formação v11.1 sem correções
ret = pl.read_parquet('data/audits/formacao_v11_1_20261004/resultado_sem_correcoes/retornos_formacao.parquet')
print('formacao dtypes', ret.schema['formation_date'], ret.schema['entry'])
for f in ['correcoes.csv', 'correcoes.parquet']:
    corr = load_return_corrections(f'{T}/{f}')
    r2 = ret.with_columns([pl.col(k).cast(pl.String).str.slice(0, 10).str.to_date() for k in ['formation_date', 'entry', 'exit']]) if ret.schema['formation_date'] != pl.Date else ret
    o = apply_return_corrections(r2, corr, strict=True)
    hit = o.filter(pl.col('return_correction_evidence').is_not_null())
    print(f, 'aplicadas', hit.height, 'linhas', o.height, '==', r2.height)
    print(hit.select('company_id', 'formation_date', 'provider_symbol', 'entry', 'exit', 'return_original', 'return_yahoo_adj', 'return_correction_type', 'return_status', 'entry_traded', 'exit_traded', 'entry_price_source').to_pandas().to_string())
    # demais linhas inalteradas
    other = o.filter(pl.col('return_correction_evidence').is_null()).select('company_id', 'formation_date', 'return_yahoo_adj').sort('company_id', 'formation_date')
    base = r2.join(hit.select('company_id', 'formation_date'), on=['company_id', 'formation_date'], how='anti').select('company_id', 'formation_date', 'return_yahoo_adj').sort('company_id', 'formation_date')
    print('  demais inalteradas:', other.equals(base))
json.dump({k: {a: (str(b) if isinstance(b, Dd) else b) for a, b in v.items()} for k, v in out.items()}, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
