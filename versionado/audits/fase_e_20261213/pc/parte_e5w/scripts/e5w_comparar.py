"""E5w: compara controle (chave desligada) com a _e5u e a ligada com o controle.
- tabelas iguais ou não (controle x _e5u; ligada x controle);
- posições de tesouraria ITR/DFP cuja base, origem, referência efetiva ou quantidade muda (controle -> ligada);
- linhas da capitalização que mudam, atribuídas à posição (tes_doc_ON/PN antes ou depois entre os documentos das posições que mudam);
- origem documento_anterior -> data_do_balanco_sem_prova_nas_emitidas, e quantas mudam de referência efetiva;
- Magnesita 12/2015 a 07/2016.
Uso: e5w_comparar.py <e5u> <controle> <ligada> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
U, C, L, O = [Path(x) for x in sys.argv[1:5]]; O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(500); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(60)
def p(t, x): print('\n###', t); print(x)
nomes = lambda b: {str(f.relative_to(b)).replace('\\', '/') for f in b.rglob('*.parquet') if 'conferencia' not in f.parts}
def tabelas(a, b, rot):
    na, nb = nomes(a), nomes(b); T = []
    for f in sorted(na | nb):
        if f not in na or f not in nb: T.append({'tabela': f, 'igual': False, 'linhas_a': None, 'linhas_b': None, 'nota': 'só num lado'}); continue
        x, y = pl.read_parquet(a / f), pl.read_parquet(b / f)
        T.append({'tabela': f, 'igual': x.equals(y, null_equal=True), 'linhas_a': x.height, 'linhas_b': y.height, 'nota': '' if x.columns == y.columns else 'colunas diferentes'})
    T = pl.DataFrame(T, infer_schema_length=None); T.write_csv(O / f'tabelas_{rot}.csv')
    p(f'tabelas {rot}: comparadas {T.height}, iguais {T["igual"].sum()}', T.filter(~c('igual')))
    return T
T1 = tabelas(U, C, 'controle_x_e5u'); T2 = tabelas(C, L, 'ligada_x_controle')
K = ['company_id', 'finalidade', 'ano_mes']; f = 'dados/capitalizacao_documental.parquet'
def dif_cap(a, b, rot):
    x, y = pl.read_parquet(a / f), pl.read_parquet(b / f)
    j = x.join(y, on=K, how='full', suffix='_b', coalesce=True); cols = [k for k in x.columns if k not in K]
    ne = pl.any_horizontal([c(k).ne_missing(c(k + '_b')) for k in cols])
    d = j.filter(ne).with_columns(cols_mudam=pl.concat_str([pl.when(c(k).ne_missing(c(k + '_b'))).then(pl.lit(k + ' ')).otherwise(pl.lit('')) for k in cols]).str.strip_chars())
    d.write_csv(O / f'capitalizacao_{rot}.csv'); print(f'\n### capitalização {rot}: linhas que mudam {d.height}')
    return d, cols
D1, _ = dif_cap(U, C, 'controle_x_e5u')
if D1.height:
    p('controle x e5u por companhia', D1.group_by('company_id').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('len', descending=True).head(40))
D2, cols = dif_cap(C, L, 'ligada_x_controle')
# posições de tesouraria
k = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
v = ['tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva', 'ln_tes_base_pre', 'ln_tes_base_pos']
tc = pl.read_parquet(C / 'dados/acoes_docs_tesouraria.parquet').select(*k, *v)
tl = pl.read_parquet(L / 'dados/acoes_docs_tesouraria.parquet').select(*k, *v)
J = tc.join(tl, on=k, how='full', suffix='_lig', coalesce=True)
muda = J.filter(pl.any_horizontal([c(x).ne_missing(c(x + '_lig')) for x in ('tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva')]))
muda.write_csv(O / 'posicoes_tesouraria_que_mudam.csv')
p('posições de tesouraria que mudam, por tipo e origem antes -> depois', muda.group_by('tipo_doc', 'origem_base_tesouraria', 'origem_base_tesouraria_lig', 'base_tesouraria', 'base_tesouraria_lig',
  (c('data_ref_efetiva') != c('data_ref_efetiva_lig')).alias('ref_ef_muda')).agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('len', descending=True))
itr = muda.filter(c('tipo_doc').is_in(['ITR', 'DFP']))
p('posições ITR/DFP que mudam (todas)', itr.sort(k))
bt = itr.with_columns(b0=pl.when(c('base_tesouraria') == 'pos_evento').then(pl.lit('pos')).otherwise(pl.lit('pre')), b1=pl.when(c('base_tesouraria_lig') == 'pos_evento').then(pl.lit('pos')).otherwise(pl.lit('pre'))).filter(c('b0') != c('b1'))
p(f'posições ITR/DFP com base trocada (pre<->pos): {bt.height}, cias {bt["company_id"].n_unique()}', bt.select(*k, 'tesouraria', 'base_tesouraria', 'base_tesouraria_lig', 'origem_base_tesouraria_lig', 'data_ref_efetiva', 'data_ref_efetiva_lig'))
da = tc.filter(c('tipo_doc').is_in(['ITR', 'DFP']), c('origem_base_tesouraria') == 'documento_anterior').join(tl.select(*k, c('origem_base_tesouraria').alias('o1'), c('data_ref_efetiva').alias('r1')), on=k)
p('ITR/DFP com origem documento_anterior no controle -> origem na ligada', da.group_by('o1', (c('data_ref_efetiva') != c('r1')).alias('ref_ef_muda')).agg(pl.len(), c('company_id').n_unique().alias('cias')))
# linhas da capitalização atribuídas
docs = itr.select('company_id', 'especie', 'doc_id').unique()
def atrib(df):
    out = []
    for r in df.iter_rows(named=True):
        a = sorted({f"{r['company_id'][-6:]} {e} {r[col]}" for e in ('ON', 'PN') for col in (f'tes_doc_{e}', f'tes_doc_{e}_b')
                    if r.get(col) is not None and docs.filter(c('company_id') == r['company_id'], c('especie') == e, c('doc_id') == str(r[col])).height})
        out.append(' | '.join(a) if a else 'sem atribuição')
    return df.with_columns(pl.Series('posicao', out, dtype=pl.String))
D2 = atrib(D2)
D2 = D2.with_columns(efeito=pl.when(c('me_documental').is_null() & c('me_documental_b').is_not_null()).then(pl.lit('NA ganha valor'))
                     .when(c('me_documental').is_not_null() & c('me_documental_b').is_null()).then(pl.lit('valor vira NA'))
                     .when(c('me_documental').ne_missing(c('me_documental_b'))).then(pl.lit('valor muda')).otherwise(pl.lit('só colunas auxiliares')),
                     variacao_pct=(c('me_documental_b') / c('me_documental') - 1) * 100)
D2.write_csv(O / 'linhas_que_mudam.csv')
p('linhas que mudam (ligada x controle), por posição e efeito', D2.group_by('posicao', 'finalidade', 'efeito').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'),
  c('variacao_pct').min().alias('min_pct'), c('variacao_pct').max().alias('max_pct')).sort('posicao', 'finalidade'))
p('resumo', D2.group_by('efeito', (c('posicao') == 'sem atribuição').alias('sem_atrib')).agg(pl.len(), c('company_id').n_unique().alias('cias')))
mg = pl.read_parquet(C / f).join(pl.read_parquet(L / f), on=K, how='inner', suffix='_lig').filter(c('company_id') == 'BR_CVM_020842', c('ano_mes') >= '2015-12', c('ano_mes') <= '2016-07')
sel = [x for kk in ['me_documental', 'emitidas_ON', 'tes_ON', 'q_ON', 'doc_ON', 'tes_doc_ON'] for x in (kk, kk + '_lig')]
mg = mg.select(*K, *sel).sort(K); mg.write_csv(O / 'magnesita.csv'); p('Magnesita 020842 (controle | ligada)', mg)
