"""E5z3: guarda da espécie + merge do PR 130. Compara a E5z3 com a E5z2 (tesouraria, temporal, linhas) e com a _r28b (as 3 linhas do PR 130).
Uso: e5z3_comparar.py <_r27> <e5z2> <_r28b> <e5z3> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
R27, Z2, R28, Z3 = (Path(x) / 'dados' for x in sys.argv[1:5]); O = Path(sys.argv[5]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_rows(300); pl.Config.set_fmt_str_lengths(50)
def p(t, x): print('\n###', t); print(x)
def iguais(a, b):
    if a.columns != b.columns: return 'colunas ' + ','.join(sorted(set(a.columns) ^ set(b.columns)))
    if a.equals(b): return 'igual'
    try: return 'ordem' if a.sort(a.columns).equals(b.sort(b.columns)) else f'conteúdo {a.height}->{b.height}'
    except Exception: return f'conteúdo {a.height}->{b.height}'
rows = []
for f in sorted(Z2.glob('*.parquet')):
    g = Z3 / f.name
    rows.append({'tabela': f.name, 'e5z2_vs_e5z3': iguais(pl.read_parquet(f), pl.read_parquet(g)) if g.exists() else 'falta',
                 'r28b_vs_e5z3': iguais(pl.read_parquet(R28 / f.name), pl.read_parquet(g)) if (R28 / f.name).exists() and g.exists() else '-'})
for g in sorted(Z3.glob('*.parquet')):
    if not (Z2 / g.name).exists(): rows.append({'tabela': g.name, 'e5z2_vs_e5z3': 'só na e5z3', 'r28b_vs_e5z3': iguais(pl.read_parquet(R28 / g.name), pl.read_parquet(g)) if (R28 / g.name).exists() else 'só na e5z3'})
T = pl.DataFrame(rows); p('tabelas: E5z2 contra E5z3 e _r28b contra E5z3', T.filter(c('e5z2_vs_e5z3') != 'igual'))
print('iguais à E5z2:', T.filter(c('e5z2_vs_e5z3') == 'igual').height, 'de', T.height)
# tesouraria
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
V = ['tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos']
A = pl.read_parquet(Z2 / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
B = pl.read_parquet(Z3 / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
J = A.select(*K, *V).join(B.select(*K, *V), on=K, how='full', suffix='_z3', coalesce=True)
dif = J.filter(pl.any_horizontal(*[~c(v).eq_missing(c(v + '_z3')) for v in V]))
p(f'acoes_docs_tesouraria: {A.height} -> {B.height} posições; diferem {dif.height}', dif)
cA = A.filter(c('conferencia_tesouraria_vizinhos').is_not_null()); cB = B.filter(c('conferencia_tesouraria_vizinhos').is_not_null())
p(f'conferidas: E5z2 {cA.height}, E5z3 {cB.height}', cA.group_by('conferencia_tesouraria_vizinhos').agg(pl.len().alias('e5z2')).join(cB.group_by('conferencia_tesouraria_vizinhos').agg(pl.len().alias('e5z3')), on='conferencia_tesouraria_vizinhos', how='full', coalesce=True).sort('conferencia_tesouraria_vizinhos'))
esp = ['especie_do_fre_da_mesma_referencia', 'especie_do_documento_anterior']
eA = cA.filter(c('conferencia_tesouraria_vizinhos').is_in(esp)).select(*K, *V); eB = cB.filter(c('conferencia_tesouraria_vizinhos').is_in(esp)).select(*K, *V)
p(f'trocas de espécie: E5z2 {eA.height} posições ({eA.select("company_id", "doc_id").n_unique()} documentos), E5z3 {eB.height} ({eB.select("company_id", "doc_id").n_unique()}); na E5z2 e não na E5z3', eA.join(eB, on=K + V, how='anti'))
p('na E5z3 e não na E5z2', eB.join(eA, on=K + V, how='anti'))
# temporal
TA = pl.read_parquet(Z2 / 'acoes_docs_tesouraria_temporal.parquet'); TB = pl.read_parquet(Z3 / 'acoes_docs_tesouraria_temporal.parquet')
so_a = TA.join(TB, on=TA.columns, how='anti', nulls_equal=True); so_b = TB.join(TA, on=TA.columns, how='anti', nulls_equal=True)
p(f'temporal: {TA.height} -> {TB.height}; só na E5z2 {so_a.height}, só na E5z3 {so_b.height}', pl.concat([so_a.with_columns(lado=pl.lit('e5z2')), so_b.with_columns(lado=pl.lit('e5z3'))]).select('lado', 'company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria').sort('company_id', 'doc_id', 'especie', 'lado'))
# linhas
KL = ['company_id', 'finalidade', 'ano_mes']
L = {n: pl.read_parquet(d / 'capitalizacao_documental.parquet') for n, d in (('r27', R27), ('e5z2', Z2), ('r28b', R28), ('e5z3', Z3))}
print('colunas novas da capitalização na E5z3 contra a E5z2:', sorted(set(L['e5z3'].columns) - set(L['e5z2'].columns)))
comuns = [x for x in L['e5z2'].columns if x in L['e5z3'].columns and x not in KL]
def mudam(a, b, cols):
    j = L[a].select(*KL, *cols).join(L[b].select(*KL, *cols), on=KL, how='full', suffix='_b', coalesce=True)
    return j.filter(pl.any_horizontal(*[~c(x).eq_missing(c(x + '_b')) for x in cols]))
m = mudam('e5z2', 'e5z3', comuns)
p(f'linhas da E5z2 contra a E5z3 que mudam em alguma coluna: {m.height}, por companhia', m.group_by('company_id').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id'))
for x in comuns:
    n = m.filter(~c(x).eq_missing(c(x + '_b'))).height
    if n: print(f'  coluna {x}: {n} linhas')
m.write_csv(O / 'linhas_e5z2_vs_e5z3.csv')
vcols = [x for x in ['me_documental', 'tes_ON', 'tes_PN', 'emitidas_ON', 'emitidas_PN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN'] if x in comuns]
mv = mudam('e5z2', 'e5z3', vcols)
p(f'linhas da E5z2 contra a E5z3 que mudam em valor, tesouraria, emitidas ou causa: {mv.height}', mv.select(*KL, *[y for x in vcols for y in (x, x + '_b')]))
# efeito do PR 129 nas duas bases: (E5z2 vs _r27) contra (E5z3 vs _r28b)
mc = [x for x in ['me_documental', 'tes_ON', 'tes_PN'] if x in comuns]
s1 = mudam('r27', 'e5z2', mc).select(KL); s2 = mudam('r28b', 'e5z3', mc).select(KL)
p(f'linhas que o PR 129 muda: sobre a _r27 {s1.height}, sobre a _r28b {s2.height}; diferença dos conjuntos', pl.concat([s1.join(s2, on=KL, how='anti').with_columns(so=pl.lit('só sobre a _r27')), s2.join(s1, on=KL, how='anti').with_columns(so=pl.lit('só sobre a _r28b'))]))
# as 3 linhas do PR 130
tres = pl.DataFrame({'company_id': ['BR_CVM_011312', 'BR_CVM_012653', 'BR_CVM_016101'], 'ano_mes': ['2024-05', '2014-03', '2025-06'], 'finalidade': ['mensal'] * 3})
dcols = [x for x in L['e5z3'].columns if x.startswith('doc_') or x.startswith('documento')][:4]
print('colunas de documento:', dcols)
out = tres
for n in ('r27', 'r28b', 'e5z2', 'e5z3'):
    out = out.join(L[n].select(*KL, *[c(x).alias(f'{x}_{n}') for x in ['me_documental', 'tes_ON', 'tes_PN', *dcols]]), on=KL, how='left')
out.write_csv(O / 'tres_linhas_pr130.csv')
for r in out.iter_rows(named=True):
    print(f"\n### {r['company_id']} {r['ano_mes']}")
    print(pl.DataFrame([{'rodada': n, **{x: r.get(f'{x}_{n}') for x in ['me_documental', 'tes_ON', 'tes_PN', *dcols]}} for n in ('r27', 'r28b', 'e5z2', 'e5z3')]))
x = mudam('r28b', 'e5z3', [y for y in L['r28b'].columns if y in L['e5z3'].columns and y not in KL]).join(tres, on=KL)
p('as 3 linhas: colunas que diferem entre a _r28b e a E5z3', x)
