"""E5z, complemento. Uso: e5z_complemento.py <pacote> <saída>
(a) casos: todas as posições de tesouraria e de emitidas (todas as fontes) de 020028, 022365, 027910, 013986, 004537, 019615, 006505, 021180, com o valor bruto
    (antes do ×1000) e eventos do ledger; para ver qual escala bate com os vizinhos.
(b) detector proposto: posição ITR/DFP em que a espécie X recebe v > 0, a outra espécie do mesmo documento é zero, e no documento anterior (data_pub menor) a outra
    espécie tinha v (a 1%, 2% e 5%, ou ×1000) e X era zero; posições e linhas do painel.
(c) todas as posições ITR/DFP negativas, com a posição vizinha positiva anterior e seguinte (e a data de entrega de cada uma)."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(40)
def p(t, x): print('\n###', t); print(x)
CAP = pl.read_parquet(B / 'capitalizacao_documental.parquet'); T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet'); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet'); EV = pl.read_parquet(B / 'eventos_ledger.parquet')
print('colunas T', T.columns); print('colunas E', E.columns); print('colunas EV', EV.columns)
tc = [x for x in ['especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_tesouraria', 'escala_corrigida_x1000'] if x in T.columns]
ec = [x for x in ['especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'escala_corrigida_x1000', 'base'] if x in E.columns]
for cid in ('BR_CVM_020028', 'BR_CVM_022365', 'BR_CVM_027910', 'BR_CVM_013986', 'BR_CVM_004537', 'BR_CVM_019615', 'BR_CVM_006505', 'BR_CVM_021180'):
    t = T.filter(c('company_id') == cid).select(tc).sort('data_ref', 'data_pub', 'especie')
    if 'escala_corrigida_x1000' in t.columns: t = t.with_columns(bruto=pl.when(c('escala_corrigida_x1000')).then(c('tesouraria') / 1000).otherwise(c('tesouraria')))
    p(f'(a) tesouraria {cid}', t)
    p(f'(a) emitidas {cid}', E.filter(c('company_id') == cid).select(ec).sort('data_ref', 'data_pub', 'especie'))
    p(f'(a) eventos {cid}', EV.filter(c('company_id') == cid))
    p(f'(a) linhas {cid} com tesouraria > 0', CAP.filter(c('company_id') == cid, (c('tes_ON') != 0) | (c('tes_PN') != 0)).select('finalidade', 'ano_mes', 'me_documental', 'emitidas_ON', 'tes_ON', 'tes_doc_ON', 'tes_ref_ON', 'emitidas_PN', 'tes_PN', 'tes_doc_PN', 'tes_ref_PN').sort('ano_mes', 'finalidade'))
# (b)
I = T.filter(c('tipo_doc').is_in(['ITR', 'DFP'])).select('company_id', c('doc_id').cast(pl.String), 'data_ref', 'data_pub', 'especie', 'tesouraria')
W = I.pivot(on='especie', index=['company_id', 'doc_id', 'data_ref', 'data_pub'], values='tesouraria', aggregate_function='first').sort('company_id', 'data_pub', 'data_ref')
for k in ('ON', 'PN'):
    if k not in W.columns: W = W.with_columns(pl.lit(None, pl.Float64).alias(k))
W = W.with_columns(ON_ant=c('ON').shift(1).over('company_id'), PN_ant=c('PN').shift(1).over('company_id'), doc_ant=c('doc_id').shift(1).over('company_id'), ref_ant=c('data_ref').shift(1).over('company_id'))
def casa(a, b, tol): return ((a / b).log().abs() < tol) | ((a / (b * 1000)).log().abs() < tol) | ((a * 1000 / b).log().abs() < tol)
res = []
for tol in (0.01, 0.02, 0.05):
    for x, y in (('ON', 'PN'), ('PN', 'ON')):
        f = W.filter(c(x) > 0, c(y).fill_null(0) == 0, c(f'{y}_ant') > 0, c(f'{x}_ant').fill_null(0) == 0).filter(casa(c(x), c(f'{y}_ant'), tol))
        res.append(f.with_columns(especie=pl.lit(x), tol=pl.lit(tol)))
R = pl.concat(res).sort('tol', 'company_id', 'data_ref')
lin = pl.concat([CAP.select('company_id', 'finalidade', 'ano_mes', pl.lit(k).alias('especie'), c(f'tes_doc_{k}').cast(pl.String).alias('doc_id'), c(f'tes_{k}').alias('tes'), c(f'emitidas_{k}').alias('emitidas')) for k in ('ON', 'PN')])
RL = R.join(lin, on=['company_id', 'especie', 'doc_id'])
p('(b) posições pelo detector proposto', R.select('tol', 'company_id', 'especie', 'doc_id', 'data_ref', 'data_pub', 'ON', 'PN', 'doc_ant', 'ref_ant', 'ON_ant', 'PN_ant'))
p('(b) contagem por tolerância', R.group_by('tol').agg(pl.len().alias('posicoes'), c('company_id').n_unique().alias('cias')).join(RL.group_by('tol').agg(pl.struct('company_id', 'finalidade', 'ano_mes').n_unique().alias('linhas'), (c('tes') / c('emitidas')).max().alias('fracao_max')), on='tol', how='left').sort('tol'))
p('(b) linhas por companhia e documento (tol 0,05)', RL.filter(c('tol') == 0.05).group_by('company_id', 'especie', 'doc_id').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), (c('tes') / c('emitidas')).max().alias('fracao_max')).sort('company_id', 'de'))
R.write_csv(O / 'b_detector_proposto.csv'); RL.write_csv(O / 'b_detector_linhas.csv')
# (c)
N = T.filter(c('tesouraria') < 0)
p('(c) posições negativas por tipo', N.group_by('tipo_doc').agg(pl.len(), c('company_id').n_unique().alias('cias'), c('company_id').unique().sort().alias('lista')))
NI = N.filter(c('tipo_doc').is_in(['ITR', 'DFP']))
out = []
for r in NI.iter_rows(named=True):
    q = T.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('tesouraria') > 0)
    ant = q.filter(c('data_ref') < r['data_ref']).sort('data_ref', 'data_pub').tail(1).to_dicts(); seg = q.filter(c('data_ref') > r['data_ref']).sort('data_ref', 'data_pub').head(1).to_dicts()
    mesma = q.filter(c('data_ref') == r['data_ref']).sort('data_pub').head(1).to_dicts()
    def d(z, s): return {f'{s}_doc': z[0]['doc_id'] if z else None, f'{s}_tipo': z[0]['tipo_doc'] if z else None, f'{s}_ref': z[0]['data_ref'] if z else None, f'{s}_pub': z[0]['data_pub'] if z else None, f'{s}_q': z[0]['tesouraria'] if z else None}
    out.append({k: r[k] for k in ('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tesouraria')} | d(ant, 'ant') | d(mesma, 'mesma_ref') | d(seg, 'seg'))
C = pl.DataFrame(out, infer_schema_length=None); C.write_csv(O / 'c_negativas_itr_vizinhas.csv'); p('(c) ITR/DFP negativas e vizinhas positivas', C)
