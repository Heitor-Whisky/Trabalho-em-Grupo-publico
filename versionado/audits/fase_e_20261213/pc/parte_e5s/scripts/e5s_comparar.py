"""E5s: compara todas as tabelas da rodada nova com a _e5p e atribui cada linha que muda da capitalização a uma das três conversões curadas.
Atribuição: mesma companhia, linha com data da quantidade a partir da vigência (ou da comprovação), e mudança de valor; o efeito é conferido contra o saldo da PN que passa para a ON.
Uso: e5s_comparar.py <e5p> <e5s> <saída>"""
import sys, json; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); R, N, O = [Path(x) for x in sys.argv[1:4]]; O.mkdir(parents=True, exist_ok=True); c = pl.col
CONV = {'BR_CVM_014826': ('PN->ON 2020-02-29 (comprovada em 2020-02-21)', '2020-02'), 'BR_CVM_002429': ('PN->ON 2020-12-12 (comprovada em 2020-12-08)', '2020-12'), 'BR_CVM_017892': ('PN->ON 2016-08-20, comprovado_em 2016-08-16', '2016-08')}
def p(t, x): print('\n###', t); [print('  ', r) for r in (x.rows(named=True) if isinstance(x, pl.DataFrame) else x)]
nomes = lambda b: {str(f.relative_to(b)).replace('\\', '/') for f in b.rglob('*.parquet') if 'conferencia' not in f.parts}
a, b = nomes(R), nomes(N); p('tabelas só na e5p / só na E5s', [(sorted(a - b), sorted(b - a))]); T = []
for f in sorted(a & b):
    x, y = pl.read_parquet(R / f), pl.read_parquet(N / f); ig = x.equals(y, null_equal=True); d = {'tabela': f, 'linhas_e5p': x.height, 'linhas_e5s': y.height, 'igual': ig, 'regravada': (R / f).stat().st_mtime_ns != (N / f).stat().st_mtime_ns, 'mesma_ordem': None, 'so_e5p': None, 'so_e5s': None}
    if not ig and x.columns == y.columns:
        s = [pl.struct(x.columns).hash().alias('h')]; hx, hy = x.select(s), y.select(s); nx, ny = hx.group_by('h').len(), hy.group_by('h').len()
        j = nx.join(ny, on='h', how='full', coalesce=True).fill_null(0).with_columns(c('len').cast(pl.Int64), c('len_right').cast(pl.Int64)); d |= {'so_e5p': j.select((c('len') - c('len_right')).clip(0)).sum().item(), 'so_e5s': j.select((c('len_right') - c('len')).clip(0)).sum().item()}
    T.append(d)
T = pl.DataFrame(T, infer_schema_length=None); T.write_csv(O / 'tabelas_comparadas.csv'); p('tabelas', [{'comparadas': T.height, 'iguais': T['igual'].sum()}]); p('tabelas diferentes', T.filter(~c('igual')))
K = ['company_id', 'finalidade', 'ano_mes']; f = 'dados/capitalizacao_documental.parquet'; x, y = pl.read_parquet(R / f), pl.read_parquet(N / f)
p('chave e colunas', [(x.select(K).is_duplicated().sum(), x.columns == y.columns, x.height, y.height)]); j = x.join(y, on=K, how='full', suffix='_e5s', coalesce=True); cols = [k for k in x.columns if k not in K]
dif = {k: j[k].ne_missing(j[k + '_e5s']) for k in cols if x.schema[k] == y.schema.get(k)}; m = pl.DataFrame(dif).select(pl.any_horizontal(pl.all())).to_series(); z = j.filter(m)
quais = pl.DataFrame({k: v.filter(m) for k, v in dif.items()}); muda = [' '.join(k for k in quais.columns if r[k]) for r in quais.iter_rows(named=True)]
p('colunas que mudam', [(k, int(quais[k].sum())) for k in quais.columns if quais[k].sum()])
V = [k for k in ('emitidas_ON', 'emitidas_PN', 'tes_ON', 'tes_PN', 'q_ON', 'q_PN') if k in cols]; L = z.select(*K, valor_antes='me_documental', valor_depois='me_documental_e5s', *[e for k in V for e in (c(k).alias(k + '_antes'), c(k + '_e5s').alias(k + '_depois'))]).with_columns(variacao_pct=(c('valor_depois') / c('valor_antes') - 1) * 100, colunas=pl.Series(muda))
L = L.with_columns(conversao=c('company_id').replace_strict({k: v[0] for k, v in CONV.items()}, default=None), desde=c('company_id').replace_strict({k: v[1] for k, v in CONV.items()}, default=None)).with_columns(atribuivel=(c('conversao').is_not_null() & (c('ano_mes') >= c('desde'))).fill_null(False)).drop('desde').sort(K)
SO_ETIQUETA = c('conversao').is_not_null() & (c('colunas') == 'recon_seguinte_PN recon_seguinte_ON')      # última posição antes da conversão: muda só a etiqueta da reconciliação com o documento seguinte
L = L.with_columns(tipo=pl.when(SO_ETIQUETA).then(pl.lit('só etiqueta de reconciliação')).when('atribuivel').then(pl.lit('valor')).otherwise(pl.lit('sem atribuição')), atribuivel=c('atribuivel') | SO_ETIQUETA)
L.filter('atribuivel').write_csv(O / 'linhas_que_mudam.csv'); L.filter(~c('atribuivel')).write_csv(O / 'linhas_sem_atribuicao.csv')
TES_PN = {'BR_CVM_014826': 233000.0, 'BR_CVM_002429': 2352000.0, 'BR_CVM_017892': 4910996.0}      # tesouraria PN da última posição antes da conversão (evidencia_tesouraria.csv)
A = L.filter(c('tipo') == 'valor').with_columns(tes=c('company_id').replace_strict(TES_PN, default=None)); p('conferência: a ON em tesouraria sobe exatamente a PN convertida; emitidas ON não mudam', A.group_by('company_id').agg(pl.len(), ((c('tes_ON_depois') - c('tes_ON_antes')) == c('tes')).all().alias('tesouraria_confere'), (c('emitidas_ON_depois') == c('emitidas_ON_antes')).all().alias('emitidas_iguais')).sort('company_id'))
p('linhas', L.drop('colunas')); p('sem atribuição', L.filter(~c('atribuivel')))
p('resumo', L.with_columns(muda_valor=c('valor_antes').ne_missing(c('valor_depois'))).group_by('company_id', 'finalidade', 'muda_valor', 'tipo').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('variacao_pct').min().alias('min'), c('variacao_pct').max().alias('max'), (c('valor_depois') - c('valor_antes')).sum().alias('efeito_rs')).sort('company_id', 'finalidade'))
# depois da capitalização: cada tabela diferente, linhas que mudam por companhia
for r in T.filter(~c('igual') & (c('tabela') != f)).iter_rows(named=True):
    u, w = pl.read_parquet(R / r['tabela']), pl.read_parquet(N / r['tabela'])
    if u.columns != w.columns: p('colunas diferentes ' + r['tabela'], [(set(w.columns) ^ set(u.columns),)]); continue
    e = pl.concat([u.join(w, on=u.columns, how='anti', nulls_equal=True).with_columns(lado=pl.lit('e5p')), w.join(u, on=u.columns, how='anti', nulls_equal=True).with_columns(lado=pl.lit('e5s'))]); e.write_csv(O / (Path(r['tabela']).stem + '_muda.csv')) if not any(isinstance(t, (pl.List, pl.Struct)) for t in e.dtypes) else None
    p(r['tabela'], e.group_by([k for k in ('company_id', 'lado') if k in e.columns]).len().sort(pl.all()))
