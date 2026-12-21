"""E5aa2: PR 132 (VIZINHA_DISTANTE_IGUAL e ITEM_15_1_CONFIRMA) contra a _r29d. Uso: e5aa2_comparar.py <_r29d> <e5aa2> <item_15_1.csv> <saída>"""
import sys, csv; from pathlib import Path; from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, B = (Path(x) / 'dados' for x in sys.argv[1:3]); ITEM = sys.argv[3]; O = Path(sys.argv[4]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(400); pl.Config.set_fmt_str_lengths(60)
def p(t, x=None): print('\n###', t); x is not None and print(x)
def eq(a, b):
    if a.columns != b.columns: return 'colunas ' + ','.join(sorted(set(a.columns) ^ set(b.columns)))
    if a.equals(b): return 'igual'
    return 'ordem' if a.sort(a.columns).equals(b.sort(b.columns)) else f'conteúdo {a.height}->{b.height}'
T = [{'tabela': f.name, 'r29d_vs_e5aa2': eq(pl.read_parquet(f), pl.read_parquet(B / f.name)) if (B / f.name).exists() else 'falta'} for f in sorted(A.glob('*.parquet'))]
T += [{'tabela': g.name, 'r29d_vs_e5aa2': 'só na e5aa2'} for g in sorted(B.glob('*.parquet')) if not (A / g.name).exists()]
T = pl.DataFrame(T); p('tabelas que não são iguais', T.filter(~c('r29d_vs_e5aa2').is_in(['igual', 'ordem']))); print('iguais ou só ordem:', T.filter(c('r29d_vs_e5aa2').is_in(['igual', 'ordem'])).height, 'de', T.height)
# ---------- (a) tesouraria principal
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
ta = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); tb = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
print('colunas tesouraria:', tb.columns)
V = [x for x in ['tesouraria', 'estado_tesouraria', 'escala_corrigida_x1000', 'conferencia_tesouraria_vizinhos'] if x in tb.columns]
sa = ta.join(tb, on=ta.columns, how='anti', nulls_equal=True); sb = tb.join(ta, on=tb.columns, how='anti', nulls_equal=True)
j = ta.select(*K, *V).join(tb.select(*K, 'data_pub', *V), on=K, how='full', suffix='_e5aa2', coalesce=True)
dif = j.filter(pl.any_horizontal(*[~c(v).eq_missing(c(v + '_e5aa2')) for v in V]))
p(f'(a) acoes_docs_tesouraria: linhas diferentes em alguma coluna: {sa.height} -> {sb.height}; em valor/estado/escala/conferência: {dif.height}', dif.sort('company_id', 'data_ref', 'especie'))
dif.write_csv(O / 'a_tesouraria_principal_muda.csv')
p('(a) por causa nova', dif.group_by('conferencia_tesouraria_vizinhos_e5aa2').agg(pl.len().alias('posicoes'), c('company_id').n_unique().alias('companhias'), c('company_id').unique().sort().str.join(' ')))
outras = sa.join(dif.select(K), on=K, how='anti')
if outras.height: p('(a) linhas que mudam em outra coluna', outras)
# temporal
qa = pl.read_parquet(A / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String)); qb = pl.read_parquet(B / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
xa = qa.join(qb, on=qa.columns, how='anti', nulls_equal=True); xb = qb.join(qa, on=qb.columns, how='anti', nulls_equal=True)
cols_t = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria', 'escala_corrigida_x1000'] if x in qb.columns]
tt = pl.concat([xa.select(cols_t).with_columns(lado=pl.lit('r29d')), xb.select(cols_t).with_columns(lado=pl.lit('e5aa2'))]).sort('company_id', 'doc_id', 'especie', 'estado_desde', 'lado')
p(f'(a) temporal: {qa.height} -> {qb.height}; só na _r29d {xa.height}, só na E5aa2 {xb.height}', tt); tt.write_csv(O / 'a_tesouraria_temporal_muda.csv')
# ---------- (b) linhas
KL = ['company_id', 'finalidade', 'ano_mes']
La = pl.read_parquet(A / 'capitalizacao_documental.parquet'); Lb = pl.read_parquet(B / 'capitalizacao_documental.parquet')
com = [x for x in La.columns if x in Lb.columns and x not in KL]
jl = La.select(*KL, *com).join(Lb.select(*KL, *com), on=KL, how='full', suffix='_b', coalesce=True)
mud = jl.filter(pl.any_horizontal(*[~c(x).eq_missing(c(x + '_b')) for x in com]))
print('\nfinalidades:', La['finalidade'].unique().to_list())
p(f'(b) linhas que mudam em alguma coluna: {mud.height}', mud.group_by('company_id', 'finalidade').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id', 'finalidade'))
for x in com:
    n = mud.filter(~c(x).eq_missing(c(x + '_b'))).height
    if n: print(f'  coluna {x}: {n}')
vc = [x for x in ['me_documental', 'tes_ON', 'tes_PN', 'emitidas_ON', 'emitidas_PN', 'circ_ON', 'circ_PN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN'] if x in com]
mv = jl.filter(pl.any_horizontal(*[~c(x).eq_missing(c(x + '_b')) for x in vc])).select(*KL, *[y for x in vc for y in (x, x + '_b')]).sort(KL)
p(f'(b) linhas que mudam em valor, tesouraria, emitidas, circulação ou causa: {mv.height}', mv); mv.write_csv(O / 'b_linhas_mudam.csv')
# ---------- (c) confirmações por posição distante e pelo item 15.1 (reconstrução, sem eventos: razão crua)
it = pl.read_csv(ITEM, schema_overrides={'id_rad': pl.String}).with_columns(c('data_entrega').str.to_date())
pos = tb.filter(c('tesouraria').is_not_null(), c('tesouraria') >= 0, ~c('estado_tesouraria').str.starts_with('indeterminada_'), c('data_ref').is_not_null())
conf = tb.filter(c('conferencia_tesouraria_vizinhos').str.contains('distante|15_1')).sort('company_id', 'data_ref', 'especie')
rc = []
for r in conf.iter_rows(named=True):
    if 'distante' in r['conferencia_tesouraria_vizinhos']:
        q = pos.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('doc_id') != r['doc_id'])
        for lado, qq in (('anterior', q.filter(c('data_ref') <= r['data_ref']).sort('data_ref', 'data_pub', 'doc_id', 'versao').tail(1)),
                         ('seguinte', q.filter(c('data_ref') >= r['data_ref']).sort('data_ref', 'data_pub', 'doc_id', 'versao', descending=[False, True, True, True]).head(1))):
            for s in qq.iter_rows(named=True):
                rc.append({'company_id': r['company_id'], 'especie': r['especie'], 'tipo_doc': r['tipo_doc'], 'doc_id': r['doc_id'], 'data_ref': r['data_ref'], 'data_pub': r['data_pub'],
                           'tesouraria': r['tesouraria'], 'causa': r['conferencia_tesouraria_vizinhos'], 'fonte': 'posicao_' + lado, 'doc_fonte': f"{s['tipo_doc']} {s['doc_id']} v{s['versao']}",
                           'ref_fonte': s['data_ref'], 'entrega_fonte': s['data_pub'], 'dias': (s['data_ref'] - r['data_ref']).days, 'valor_fonte': s['tesouraria'],
                           'razao_crua': (r['tesouraria'] / s['tesouraria']) if s['tesouraria'] else None})
    if '15_1' in r['conferencia_tesouraria_vizinhos']:
        q = it.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], (c('data_entrega') - pl.lit(r['data_ref'])).dt.total_days().abs() <= 400)
        for lado, qq in (('anterior', q.filter(c('data_entrega') <= r['data_ref']).sort('data_entrega').tail(1)), ('seguinte', q.filter(c('data_entrega') > r['data_ref']).sort('data_entrega').head(1))):
            for s in qq.iter_rows(named=True):
                rc.append({'company_id': r['company_id'], 'especie': r['especie'], 'tipo_doc': r['tipo_doc'], 'doc_id': r['doc_id'], 'data_ref': r['data_ref'], 'data_pub': r['data_pub'],
                           'tesouraria': r['tesouraria'], 'causa': r['conferencia_tesouraria_vizinhos'], 'fonte': 'item_15_1_' + lado, 'doc_fonte': f"FRE {s['id_rad']} v{s['versao']}",
                           'ref_fonte': None, 'entrega_fonte': s['data_entrega'], 'dias': (s['data_entrega'] - r['data_ref']).days, 'valor_fonte': s['quantidade'],
                           'razao_crua': (r['tesouraria'] / s['quantidade']) if s['quantidade'] else None})
rc = pl.DataFrame(rc, infer_schema_length=None) if rc else pl.DataFrame()
p(f'(c) fontes das {conf.height} confirmações (posição distante mais próxima de cada lado e item 15.1 a até 400 dias; razão crua, sem eventos)', rc); rc.height and rc.write_csv(O / 'c_confirmacoes_fontes.csv')
# ---------- (d) por corte: as linhas da temporal que mudam têm fonte que bate (2%) entregue até o corte (estado_desde)?
pt = qb.filter(c('tesouraria').is_not_null(), c('tesouraria') > 0, ~c('estado_tesouraria').str.starts_with('indeterminada_'))
rd = []
for r in xb.iter_rows(named=True):
    corte = r['estado_desde']
    if r['tesouraria'] is None or r['estado_tesouraria'].startswith('indeterminada_'):
        rd.append({**{k: r[k] for k in ['company_id', 'especie', 'doc_id', 'data_ref', 'estado_desde', 'tesouraria', 'estado_tesouraria']}, 'fonte_ate_o_corte': None, 'entrega_fonte': None, 'fonte_so_depois_do_corte': None}); continue
    q = pt.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('doc_id') != r['doc_id'], (c('tesouraria') / r['tesouraria'] - 1).abs() <= 0.02) if r['tesouraria'] else pt.head(0)
    antes = q.filter(c('estado_desde') <= corte).sort('estado_desde'); depois = q.filter(c('estado_desde') > corte)
    i1 = it.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], (c('quantidade') / (r['tesouraria'] or 1) - 1).abs() <= 0.02,
                   (c('data_entrega') - pl.lit(r['data_ref'])).dt.total_days().abs() <= 400)
    ia = i1.filter(c('data_entrega') <= corte); idp = i1.filter(c('data_entrega') > corte)
    f = [f"pos {x['tipo_doc']} {x['doc_id']} ref {x['data_ref']} desde {x['estado_desde']}" for x in antes.tail(2).iter_rows(named=True)] + [f"15.1 FRE {x['id_rad']} entregue {x['data_entrega']}" for x in ia.iter_rows(named=True)]
    g = [f"pos {x['doc_id']} desde {x['estado_desde']}" for x in depois.head(2).iter_rows(named=True)] + [f"15.1 {x['id_rad']} {x['data_entrega']}" for x in idp.iter_rows(named=True)]
    rd.append({**{k: r[k] for k in ['company_id', 'especie', 'doc_id', 'data_ref', 'estado_desde', 'tesouraria', 'estado_tesouraria']}, 'fonte_ate_o_corte': ' | '.join(f) or None, 'entrega_fonte': None,
               'fonte_so_depois_do_corte': ' | '.join(g) or None})
rd = pl.DataFrame(rd, infer_schema_length=None)
p('(d) por corte (linhas da temporal só na E5aa2): fonte igual a 2% disponível até o corte', rd.drop('entrega_fonte')); rd.write_csv(O / 'd_por_corte.csv')
print('linhas confirmadas sem fonte até o corte:', rd.filter(c('fonte_ate_o_corte').is_null(), ~c('estado_tesouraria').str.starts_with('indeterminada_')).height)
# ---------- (e) 002429 e 011991
for cid in ('BR_CVM_002429', 'BR_CVM_011991'):
    x = jl.filter(c('company_id') == cid).filter(pl.any_horizontal(*[~c(v).eq_missing(c(v + '_b')) for v in vc]))
    p(f'(e) {cid}: linhas que mudam ({x.height})', x.select(*KL, *[y for v in ['me_documental', 'tes_ON', 'tes_PN', 'emitidas_ON', 'emitidas_PN', 'circ_ON', 'circ_PN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN'] if v in com for y in (v, v + '_b')]).sort('finalidade', 'ano_mes'))
p('(e) 002429 PN na principal desde 2020 (_r29d e E5aa2)', j.filter(c('company_id') == 'BR_CVM_002429', c('especie') == 'PN', c('data_ref') >= date(2020, 1, 1)).sort('data_ref'))
# ---------- (f) 011312 de 2020-10 a 2023-06
fcols = [x for x in Lb.columns if any(s in x for s in ('emitidas_', 'tes_', 'doc_', 'circ_', 'ref_ON', 'ref_PN', 'tipo_doc_')) and not x.startswith('circ_reconstruida')]
f = Lb.filter(c('company_id') == 'BR_CVM_011312', c('ano_mes').is_between(pl.lit('2020-10'), pl.lit('2023-06'))).select(*KL, *fcols).sort('finalidade', 'ano_mes')
p('(f) 011312 de 2020-10 a 2023-06 na E5aa2', f); f.write_csv(O / 'f_011312.csv')
# ---------- (g) NA por indeterminada_*
na = Lb.select(*KL, 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN').unpivot(index=KL, variable_name='col', value_name='causa').filter(c('causa').str.contains('indeterminada'))
p(f'(g) linhas com causa indeterminada_*: {na.select(KL).n_unique()} linhas', na.group_by('company_id', 'causa').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id'))
na.write_csv(O / 'g_na_indeterminada.csv')
