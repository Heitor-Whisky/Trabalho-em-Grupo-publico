"""E5y: compara a ligada (ANTECIPADO_PELA_QUANTIDADE) com o controle, no mesmo head (PR 127, c6a5e6a1).
- tabelas iguais ou não; linhas da capitalização que mudam;
- documentos de emitidas cuja base muda (rótulo novo pos_evento_antecipado_pela_quantidade e posições que mudam por causa dele);
- posições de tesouraria que mudam;
- linhas atribuídas aos documentos que mudam (doc_E ou tes_doc_E, antes ou depois);
- casos: 025399 2024-08..2025-03 (também contra o controle da E5w), 011975 2018-12..2019-07, 011258 2010-10..2011-03.
Uso: e5y_comparar.py <controle_e5w> <controle> <ligada> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
W, C, L, O = [Path(x) for x in sys.argv[1:5]]; O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(500); pl.Config.set_tbl_rows(120); pl.Config.set_fmt_str_lengths(50)
def p(t, x): print('\n###', t); print(x)
nomes = lambda b: {str(f.relative_to(b)).replace('\\', '/') for f in b.rglob('*.parquet') if 'conferencia' not in f.parts}
def tabelas(a, b, rot):
    na, nb = nomes(a), nomes(b); T = []
    for f in sorted(na | nb):
        if f not in na or f not in nb: T.append({'tabela': f, 'igual': False, 'iguais_fora_ordem': None, 'linhas_a': None, 'linhas_b': None}); continue
        x, y = pl.read_parquet(a / f), pl.read_parquet(b / f); ig = x.equals(y, null_equal=True); fo = None
        if not ig and x.columns == y.columns:
            try: fo = x.sort(x.columns, nulls_last=True).cast(pl.String).equals(y.sort(y.columns, nulls_last=True).cast(pl.String), null_equal=True)
            except Exception: fo = None
        T.append({'tabela': f, 'igual': ig, 'iguais_fora_ordem': fo, 'linhas_a': x.height, 'linhas_b': y.height})
    T = pl.DataFrame(T, infer_schema_length=None); T.write_csv(O / f'tabelas_{rot}.csv')
    p(f'tabelas {rot}: comparadas {T.height}, iguais {T["igual"].sum()}', T.filter(~c('igual')))
tabelas(C, L, 'ligada_x_controle')
K = ['company_id', 'finalidade', 'ano_mes']; f = 'dados/capitalizacao_documental.parquet'
x, y = pl.read_parquet(C / f), pl.read_parquet(L / f)
j = x.join(y, on=K, how='full', suffix='_b', coalesce=True); cols = [k for k in x.columns if k not in K]
D = j.filter(pl.any_horizontal([c(k).ne_missing(c(k + '_b')) for k in cols])).with_columns(
    cols_mudam=pl.concat_str([pl.when(c(k).ne_missing(c(k + '_b'))).then(pl.lit(k + ' ')).otherwise(pl.lit('')) for k in cols]).str.strip_chars())
print(f'\n### capitalização ligada x controle: linhas que mudam {D.height}, cias {D["company_id"].n_unique()}')
# emitidas
k = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao']
ve = ['data_ref', 'data_pub', 'emitidas_no_documento', 'emitidas', 'base_do_documento', 'data_ref_efetiva', 'ln_base_pre', 'ln_base_pos', 'fator_para_base_anterior']
ec = pl.read_parquet(C / 'dados/acoes_docs_emitidas.parquet').select(*k, *ve)
el = pl.read_parquet(L / 'dados/acoes_docs_emitidas.parquet').select(*k, *[v for v in ve if v not in ('data_ref', 'data_pub', 'emitidas_no_documento')])
EM = ec.join(el, on=k, how='full', suffix='_lig', coalesce=True).filter(pl.any_horizontal([c(v).ne_missing(c(v + '_lig')) for v in ('emitidas', 'base_do_documento', 'data_ref_efetiva')]))
EM.write_csv(O / 'emitidas_que_mudam.csv')
p('documentos de emitidas que mudam, por base antes -> depois', EM.group_by('tipo_doc', 'base_do_documento', 'base_do_documento_lig').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('len', descending=True))
novo = EM.filter(c('base_do_documento_lig').str.contains('quantidade'))
p(f'documentos que passam a {novo["base_do_documento_lig"].unique().to_list()}: {novo.height}, cias {novo["company_id"].n_unique()}', novo.sort(k))
outros = EM.filter(~c('base_do_documento_lig').str.contains('quantidade').fill_null(False))
p(f'outras posições de emitidas que mudam: {outros.height}', outros.sort(k))
tot = pl.read_parquet(L / 'dados/acoes_docs_emitidas.parquet').filter(c('base_do_documento').str.contains('quantidade'))
print('total na ligada com o rótulo novo:', tot.height, tot.group_by('tipo_doc').len().rows())
# tesouraria
kt = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
vt = ['tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva']
tc = pl.read_parquet(C / 'dados/acoes_docs_tesouraria.parquet').select(*kt, *vt); tl = pl.read_parquet(L / 'dados/acoes_docs_tesouraria.parquet').select(*kt, *vt)
TM = tc.join(tl, on=kt, how='full', suffix='_lig', coalesce=True).filter(pl.any_horizontal([c(v).ne_missing(c(v + '_lig')) for v in vt]))
TM.write_csv(O / 'tesouraria_que_muda.csv'); p(f'posições de tesouraria que mudam: {TM.height}', TM.sort(kt))
# atribuição
docs = pl.concat([EM.select('company_id', 'especie', 'doc_id'), TM.select('company_id', 'especie', 'doc_id')]).with_columns(c('doc_id').cast(pl.String)).unique()
S = {(r[0], r[1], r[2]) for r in docs.rows()}
out = []
for r in D.iter_rows(named=True):
    a = sorted({f"{r['company_id'][-6:]} {e} {r[col]}" for e in ('ON', 'PN') for col in (f'doc_{e}', f'doc_{e}_b', f'tes_doc_{e}', f'tes_doc_{e}_b')
                if r.get(col) is not None and (r['company_id'], e, str(r[col])) in S})
    out.append(' | '.join(a) if a else 'sem atribuição')
D = D.with_columns(pl.Series('posicao', out, dtype=pl.String)).with_columns(
    efeito=pl.when(c('me_documental').is_null() & c('me_documental_b').is_not_null()).then(pl.lit('NA ganha valor'))
    .when(c('me_documental').is_not_null() & c('me_documental_b').is_null()).then(pl.lit('valor vira NA'))
    .when(c('me_documental').ne_missing(c('me_documental_b'))).then(pl.lit('valor muda')).otherwise(pl.lit('só colunas auxiliares')),
    variacao_pct=(c('me_documental_b') / c('me_documental') - 1) * 100)
D.write_csv(O / 'linhas_que_mudam.csv')
p('linhas que mudam, por posição e efeito', D.group_by('company_id', 'posicao', 'finalidade', 'efeito').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'),
  c('variacao_pct').min().alias('min_pct'), c('variacao_pct').max().alias('max_pct')).sort('company_id', 'finalidade'))
p('linhas com valor que muda (todas)', D.filter(c('efeito') != 'só colunas auxiliares').select('company_id', 'finalidade', 'ano_mes', 'me_documental', 'me_documental_b', 'variacao_pct', 'posicao').sort('company_id', 'finalidade', 'ano_mes'))
p('resumo', D.group_by('efeito', (c('posicao') == 'sem atribuição').alias('sem_atrib')).agg(pl.len(), c('company_id').n_unique().alias('cias')))
# casos
cw = pl.read_parquet(W / f)
sel = ['me_documental', 'emitidas_ON', 'tes_ON', 'q_ON', 'doc_ON', 'tes_doc_ON', 'q_PN', 'doc_PN']
for cid, a, b in (('BR_CVM_025399', '2024-08', '2025-03'), ('BR_CVM_011975', '2018-11', '2019-07'), ('BR_CVM_011258', '2010-10', '2011-03')):
    g = lambda t: t.filter(c('company_id') == cid, c('ano_mes') >= a, c('ano_mes') <= b)
    m = g(x).select(*K, *sel).join(g(y).select(*K, *[s for s in sel]), on=K, suffix='_lig').join(g(cw).select(*K, c('me_documental').alias('me_controle_e5w')), on=K, how='left')
    m = m.select(*K, 'me_controle_e5w', 'me_documental', 'me_documental_lig', *[z for s in sel[1:] for z in (s, s + '_lig')]).sort('finalidade', 'ano_mes')
    m.write_csv(O / f'caso_{cid[-6:]}.csv'); p(f'caso {cid} (controle E5w | controle | ligada)', m)
