"""E5z3, terceira consulta (revisão): tesouraria em todas as colunas; colunas M1 contra a _r28b nas 64.715 linhas;
012653 2014-02/03: colunas e diferenças exatas (E5z3 - _r28b) contra (E5z2 - _r27).
Uso: e5z3_consulta3.py <_r27> <e5z2> <_r28b> <e5z3>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
R27, Z2, R28, Z3 = (Path(x) / 'dados' for x in sys.argv[1:5])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(2000)
A = pl.read_parquet(Z2 / 'acoes_docs_tesouraria.parquet'); B = pl.read_parquet(Z3 / 'acoes_docs_tesouraria.parquet')
print('colunas iguais:', A.columns == B.columns)
sa = A.join(B, on=A.columns, how='anti', nulls_equal=True); sb = B.join(A, on=A.columns, how='anti', nulls_equal=True)
print('\n### acoes_docs_tesouraria, todas as colunas: só na E5z2', sa.height, '| só na E5z3', sb.height)
print(pl.concat([sa, sb]).select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'tesouraria'))
KL = ['company_id', 'finalidade', 'ano_mes']
L = {n: pl.read_parquet(d / 'capitalizacao_documental.parquet') for n, d in (('r27', R27), ('e5z2', Z2), ('r28b', R28), ('e5z3', Z3))}
m1 = [x for x in L['e5z3'].columns if x.startswith('fre_rad_distribuicao')]
j = L['r28b'].select(*KL, *m1).join(L['e5z3'].select(*KL, *m1), on=KL, how='full', suffix='_z3', coalesce=True)
print('\n### colunas M1', m1, ': linhas', j.height, '| diferem', j.filter(pl.any_horizontal(*[~c(x).eq_missing(c(x + '_z3')) for x in m1])).height)
def cols_dif(a, b, k):
    ca = [x for x in L[a].columns if x in L[b].columns and x not in KL]
    ra = L[a].join(k, on=KL).sort(KL); rb = L[b].join(k, on=KL).sort(KL)
    return {r: [x for x in ca if not ra.filter(c('ano_mes') == r)[x].equals(rb.filter(c('ano_mes') == r)[x], check_names=False) and not (ra.filter(c('ano_mes') == r)[x].is_null().all() and rb.filter(c('ano_mes') == r)[x].is_null().all())] for r in k['ano_mes']}
k = pl.DataFrame({'company_id': ['BR_CVM_012653'] * 2, 'finalidade': ['mensal'] * 2, 'ano_mes': ['2014-02', '2014-03']})
d1 = cols_dif('r28b', 'e5z3', k); d0 = cols_dif('r27', 'e5z2', k)
for r in ('2014-02', '2014-03'):
    print(f'\n### 012653 {r}: colunas E5z3 x _r28b ({len(d1[r])}):', ','.join(d1[r]))
    print(f'colunas E5z2 x _r27 ({len(d0[r])}):', ','.join(d0[r]), '| mesmo conjunto:', set(d1[r]) == set(d0[r]))
num = [x for x in set(d1['2014-02']) | set(d1['2014-03']) | set(d0['2014-02']) | set(d0['2014-03']) if L['r27'][x].dtype.is_numeric()]
chk = [x for x in L['e5z3'].columns if x.startswith(('emitidas_', 'doc_', 'base_documento_'))]
for r in ('2014-02', '2014-03'):
    g = {n: L[n].filter(c('company_id') == 'BR_CVM_012653', c('finalidade') == 'mensal', c('ano_mes') == r) for n in L}
    print(f'\n### 012653 {r}: emitidas/doc/base_documento iguais à _r28b?', {x: g['e5z3'][x].equals(g['r28b'][x]) for x in chk})
    print(pl.DataFrame([{'coluna': x, 'e5z3_menos_r28b': (g['e5z3'][x][0] or 0) - (g['r28b'][x][0] or 0), 'e5z2_menos_r27': (g['e5z2'][x][0] or 0) - (g['r27'][x][0] or 0)} for x in sorted(num)]))
r = lambda X: X.filter(c('company_id') == 'BR_CVM_024112', c('especie') == 'PN', c('doc_id').cast(pl.String) == '160990')
ra, rb = r(A), r(B)
print('\n### 024112 PN ITR 160990: colunas que diferem')
print(pl.DataFrame([{'coluna': x, 'e5z2': str(ra[x][0]), 'e5z3': str(rb[x][0])} for x in A.columns if not ra[x].equals(rb[x]) and not (ra[x].is_null().all() and rb[x].is_null().all())]))
