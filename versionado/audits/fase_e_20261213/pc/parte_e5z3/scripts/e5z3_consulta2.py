"""E5z3: as linhas que mudam da E5z2 para a E5z3 são as que o PR 130 muda da _r27 para a _r28b? Compara as duas diferenças coluna a coluna.
Uso: e5z3_consulta2.py <_r27> <e5z2> <_r28b> <e5z3> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
R27, Z2, R28, Z3 = (Path(x) / 'dados' for x in sys.argv[1:5]); O = Path(sys.argv[5])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(250)
KL = ['company_id', 'finalidade', 'ano_mes']
L = {n: pl.read_parquet(d / 'capitalizacao_documental.parquet') for n, d in (('r27', R27), ('e5z2', Z2), ('r28b', R28), ('e5z3', Z3))}
cols = [x for x in L['r27'].columns if x not in KL and all(x in L[n].columns for n in L)]
def dif(a, b):
    j = L[a].select(*KL, *cols).join(L[b].select(*KL, *cols), on=KL, how='full', suffix='_b', coalesce=True)
    out = []
    for x in cols:
        d = j.filter(~c(x).eq_missing(c(x + '_b'))).select(*KL).with_columns(coluna=pl.lit(x))
        out.append(d)
    return pl.concat(out)
d130 = dif('r27', 'r28b'); dz = dif('e5z2', 'e5z3')
print('PR 130 (_r27 -> _r28b): células', d130.height, 'linhas', d130.select(KL).n_unique())
print('E5z2 -> E5z3: células', dz.height, 'linhas', dz.select(KL).n_unique())
so_z = dz.join(d130, on=[*KL, 'coluna'], how='anti'); so_130 = d130.join(dz, on=[*KL, 'coluna'], how='anti')
print('\n### células que mudam da E5z2 para a E5z3 e não mudam no PR 130'); print(so_z.group_by(*KL).agg(c('coluna').sort().str.join(',')).sort(KL))
print('\n### células que o PR 130 muda e não mudam da E5z2 para a E5z3'); print(so_130.group_by(*KL).agg(c('coluna').sort().str.join(',')).sort(KL))
# mesmos valores novos? para as células comuns, o valor da E5z3 é igual ao da _r28b?
com = dz.join(d130, on=[*KL, 'coluna'])
k = com.select(KL).unique()
neq = []
for x in cols:
    a = L['r28b'].join(k, on=KL).select(*KL, x); b = L['e5z3'].join(k, on=KL).select(*KL, x)
    j = a.join(b, on=KL, suffix='_z3').filter(~c(x).eq_missing(c(x + '_z3')))
    if j.height: neq.append(j.select(*KL).with_columns(coluna=pl.lit(x)))
n = pl.concat(neq) if neq else pl.DataFrame()
print('\n### nas linhas do PR 130, colunas em que a E5z3 difere da _r28b'); print(n.group_by(*KL).agg(c('coluna').sort().str.join(',')).sort(KL) if n.height else '(nenhuma)')
