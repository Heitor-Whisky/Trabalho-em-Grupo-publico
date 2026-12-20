"""E5j contra a E5i (efeito só da correção) e contra a r3 nas mudanças grandes; o que sobra de negativo, de tesouraria >= emitidas e de nulo/zero.
Uso: e5j_contra_e5i.py <pacote r3> <pacote e5i> <pacote e5j> <staging>"""
import json, sys
from pathlib import Path
import polars as pl
R, I, N, E = [Path(x) for x in sys.argv[1:5]]; c = pl.col; S = E / 'contra_e5i'; S.mkdir(exist_ok=True)
K = ['company_id', 'finalidade', 'ano_mes']; V = ['me_documental', 'tes_ON', 'tes_PN', 'tes_doc_ON', 'tes_doc_PN', 'emitidas_ON', 'emitidas_PN', 'estado_ON', 'estado_PN']
T = {n: pl.read_parquet(p / 'dados/capitalizacao_documental.parquet') for n, p in (('r3', R), ('e5i', I), ('e5j', N))}
j = T['r3'].select(K + V)
for n in ('e5i', 'e5j'): j = j.join(T[n].select(K + [c(x).alias(f'{x}_{n}') for x in V]), on=K, how='left')
res = {'linhas': {n: t.height for n, t in T.items()}}
for a, b, s in (('e5i', 'e5j', '_e5i'), ('r3', 'e5j', '')):
    d = j.filter(pl.any_horizontal([c(f'{x}{s}').ne_missing(c(f'{x}_e5j')) for x in V[:5]])).with_columns(ef=pl.when(c(f'me_documental{s}') > 0).then(c('me_documental_e5j') / c(f'me_documental{s}') - 1), dif=c('me_documental_e5j') - c(f'me_documental{s}'))
    d.write_csv(S / f'mudam_{a}_{b}.csv')
    x = c('ef').abs()
    res[f'{a}->{b}'] = d.group_by('finalidade').agg(linhas=pl.len(), companhias=c('company_id').n_unique(), efeito_bi=(c('dif').sum() / 1e9).round(3), zero=(x == 0).sum(), ate_01=((x > 0) & (x < .001)).sum(), de_01_1=((x >= .001) & (x < .01)).sum(), de_1_5=((x >= .01) & (x < .05)).sum(), acima_5=(x >= .05).sum(), sem_base=c('ef').is_null().sum(),
        ganham=((c(f'me_documental{s}').is_null() | (c(f'me_documental{s}') == 0)) & (c('me_documental_e5j') > 0)).sum(), perdem=(c(f'me_documental{s}').is_not_null() & c('me_documental_e5j').is_null()).sum()).to_dicts()
    res[f'{a}->{b} maiores R$'] = d.group_by('company_id', 'finalidade').agg(n=pl.len(), bi=(c('dif').sum() / 1e9).round(2), ef_max=x.max().round(4)).sort(c('bi').abs(), descending=True, nulls_last=True).head(8).to_dicts()
    res[f'{a}->{b} dezembro >=5% ou sem base'] = d.filter((c('finalidade') == 'dezembro_formacao') & ((x >= .05) | c('ef').is_null())).select('company_id', 'ano_mes', f'me_documental{s}', 'me_documental_e5j', 'ef', f'tes_ON{s}', 'tes_ON_e5j', f'tes_PN{s}', 'tes_PN_e5j', 'emitidas_ON_e5j', 'emitidas_PN_e5j', 'tes_doc_ON_e5j').sort('company_id', 'ano_mes').to_dicts()
for n, t in T.items():
    q = []
    for k in ('ON', 'PN'):
        q += [t.filter(c(f'tes_{k}') < 0).select(pl.lit(f'negativa_{k}').alias('o'), *K), t.filter((c(f'tes_{k}') > 0) & (c(f'tes_{k}') >= c(f'emitidas_{k}').fill_null(0))).select(pl.lit(f'alcanca_{k}').alias('o'), *K)]
    q.append(t.filter(c('me_documental') == 0).select(pl.lit('me_zero').alias('o'), *K))
    res['sobra_' + n] = pl.concat(q).group_by('o', 'finalidade').agg(pl.len(), c('company_id').unique().sort().str.slice(-6).str.join(' ').alias('cias')).sort('o', 'finalidade').to_dicts() + [{'nulos': t['me_documental'].null_count()}]
(S / 'resumo_contra_e5i.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
for k, x in res.items():
    print('###', k); [print('  ', y) for y in (x if isinstance(x, list) else [x])]
