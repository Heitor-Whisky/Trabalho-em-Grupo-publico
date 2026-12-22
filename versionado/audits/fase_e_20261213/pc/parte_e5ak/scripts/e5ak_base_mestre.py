"""E5ak: base_mestre_diaria (eA4) que muda entre a E5ai (eA4 herdado da _r39) e a E5ak (eA4 refeito): colunas que mudam por companhia, com exemplos.
Uso: e5ak_base_mestre.py <pacote_e5ai> <pacote_e5ak> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(240)
c = pl.col
PA, PB, OUT = sys.argv[1:4]
a = pl.read_parquet(PA + '/dados/base_mestre_diaria.parquet'); b = pl.read_parquet(PB + '/dados/base_mestre_diaria.parquet')
print(a.schema)
sa = a.join(b, on=a.columns, how='anti', nulls_equal=True); cias = sa['company_id'].unique().to_list(); print('companhias:', cias)
a = a.filter(c('company_id').is_in(cias)); b = b.filter(c('company_id').is_in(cias))
for k in (['data', 'ticker'], ['data', 'ticker', 'isin'], ['data', 'company_id', 'ticker', 'isin', 'source_line'], ['data', 'company_id', 'ticker', 'isin', 'source_file', 'source_line']):
    if all(x in a.columns for x in k) and a.select(k).n_unique() == a.height and b.select(k).n_unique() == b.height:
        break
print('chave', k)
val = [x for x in a.columns if x not in k and x != 'company_id']
if 'company_id' not in k:
    a = a.rename({'company_id': 'cia'}).with_columns(c('cia').alias('company_id')); b = b.rename({'company_id': 'cia'}); k = k + []
    val = val + ['cia']
j = a.join(b, on=k, how='full', suffix='_b', coalesce=True)
def dif(x):
    u, v = c(x), c(x + '_b')
    if x in a.schema and a.schema[x].is_float():
        return ~(u.eq_missing(v) | ((u - v).abs() <= 1e-9 * pl.max_horizontal(u.abs(), v.abs(), pl.lit(1.0))).fill_null(False))
    return ~u.eq_missing(v)
j = j.with_columns([dif(x).alias('d__' + x) for x in val])
res = j.with_columns(c('company_id').fill_null(c('cia_b'))).group_by('company_id').agg([c('d__' + x).sum().alias(x) for x in val])
res = res.select('company_id', *[x for x in val if res[x].sum() > 0]); print(res)
mud = [x for x in val if x in res.columns]
ex = j.filter(pl.any_horizontal([c('d__' + x) for x in mud])).select(*k, *[y for x in mud for y in (x, x + '_b')])
ex.write_csv(OUT + '/e5ak_base_mestre_dif.csv')
for cia in cias:
    e = ex.filter(c('company_id') == cia) if 'company_id' in ex.columns else ex
    print(cia); print(e.group_by(*[y for x in mud for y in (x, x + '_b')]).agg(c('data').min().alias('de'), c('data').max().alias('ate'), pl.len().alias('dias')).sort('de').head(12))
# linhas que o anti-join separa sem coluna diferente: NaN em coluna de ponto flutuante (NaN != NaN no join)
a0 = pl.read_parquet(PA + '/dados/base_mestre_diaria.parquet')
fl = [x for x, t in a0.schema.items() if t.is_float()]
nan = a0.filter(pl.any_horizontal([c(x).is_nan() for x in fl])).group_by('company_id').agg(pl.len().alias('linhas_com_NaN'), *[c(x).is_nan().sum().alias(x) for x in fl])
print('linhas com NaN na e5ai, por companhia:'); print(nan.select('company_id', 'linhas_com_NaN', *[x for x in fl if nan[x].sum() > 0]).sort('company_id'))
sb_ = a0.join(pl.read_parquet(PB + '/dados/base_mestre_diaria.parquet'), on=a0.columns, how='anti', nulls_equal=True)
print('anti-join por companhia:'); print(sb_.group_by('company_id').agg(pl.len()).sort('company_id'))
# diferença exata (sem tolerância) por coluna e a maior diferença relativa
ex2 = j.select('company_id', *[(~c(x).eq_missing(c(x + '_b'))).sum().alias(x) for x in val if x != 'cia'] if False else []) if False else None
linhas = []
for x in val:
    if x == 'cia' or x not in a.schema:
        continue
    d = j.filter(~c(x).eq_missing(c(x + '_b')))
    if d.height:
        rel = ((d[x] - d[x + '_b']).abs() / d[x].abs().clip(1e-300)).max() if a.schema[x].is_float() else None
        linhas.append({'coluna': x, 'linhas_dif_exata': d.height, 'companhias': ','.join(sorted(d['company_id'].drop_nulls().unique().to_list())), 'maior_dif_relativa': rel})
print('diferença exata por coluna:'); print(pl.DataFrame(linhas))
