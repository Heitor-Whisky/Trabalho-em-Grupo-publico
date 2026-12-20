"""E5u: compara todas as tabelas da rodada com as 10 DFP (_e5u) com a _e5p e atribui cada linha da capitalização que muda:
- 'DFP <id>': a linha nova usa uma das 10 DFP (doc_ON/doc_PN/tes_doc_ON/tes_doc_PN depois);
- 'DFP indireta': companhia de uma das 10 DFP, a partir do mês da primeira entrega, sem usar a DFP diretamente (vizinhança, reconciliação);
- 'conversão E5s': uma das 19 linhas da E5s (conversoes_curadas, já na config da E5s), com o mesmo valor depois;
- 'sem atribuição': o resto.
Uso: e5u_comparar.py <e5p> <e5u> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); R, N, O = [Path(x) for x in sys.argv[1:4]]; O.mkdir(parents=True, exist_ok=True); c = pl.col
P = Path('C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc')
LISTA = pl.read_csv(P / 'parte_e5t_dfp_10/scripts/lista.csv', infer_schema_length=0)
IDS = set(LISTA['id_rad']); CIA = LISTA.group_by('company_id').agg(c('data_entrega').min().str.slice(0, 7).alias('desde'), c('id_rad').sort().str.join(' ').alias('dfp'))
E5S = pl.read_csv(P / 'parte_e5s/saidas/linhas_que_mudam.csv', infer_schema_length=0).select('company_id', 'finalidade', 'ano_mes', c('valor_depois').cast(pl.Float64).alias('valor_e5s'), c('tipo').alias('tipo_e5s'))
E5T = pl.read_csv(P / 'parte_e5t_dfp_10/saidas/linhas_na_resolvidas.csv', infer_schema_length=0).select('company_id', 'finalidade', 'ano_mes', c('resolve'), c('valor_estimado').cast(pl.Float64, strict=False), c('motivo'))
def p(t, x): print('\n###', t); [print('  ', r) for r in (x.rows(named=True) if isinstance(x, pl.DataFrame) else x)]
nomes = lambda b: {str(f.relative_to(b)).replace('\\', '/') for f in b.rglob('*.parquet') if 'conferencia' not in f.parts}
a, b = nomes(R), nomes(N); p('tabelas só na e5p / só na e5u', [(sorted(a - b), sorted(b - a))]); T = []
for f in sorted(a & b):
    x, y = pl.read_parquet(R / f), pl.read_parquet(N / f); ig = x.equals(y, null_equal=True); d = {'tabela': f, 'linhas_e5p': x.height, 'linhas_e5u': y.height, 'igual': ig, 'so_e5p': None, 'so_e5u': None}
    if not ig and x.columns == y.columns:
        s = [pl.struct(x.columns).hash().alias('h')]; nx, ny = x.select(s).group_by('h').len(), y.select(s).group_by('h').len()
        j = nx.join(ny, on='h', how='full', coalesce=True).fill_null(0).with_columns(c('len').cast(pl.Int64), c('len_right').cast(pl.Int64)); d |= {'so_e5p': j.select((c('len') - c('len_right')).clip(0)).sum().item(), 'so_e5u': j.select((c('len_right') - c('len')).clip(0)).sum().item()}
    T.append(d)
T = pl.DataFrame(T, infer_schema_length=None); T.write_csv(O / 'tabelas_comparadas.csv'); p('tabelas', [{'comparadas': T.height, 'iguais': T['igual'].sum()}]); p('tabelas diferentes', T.filter(~c('igual')))
# entradas: o que o e02 fez com as 10 DFP
for f in ('dados/cadeia_entradas_registro_arquivados.parquet', 'dados/cadeia_entradas_itr.parquet'):
    if (N / f).exists():
        z = pl.read_parquet(N / f).filter(c('doc_id').is_in(sorted(IDS))); z.write_csv(O / (Path(f).stem + '_10_dfp.csv')); p(f + ' (10 DFP)', z)
K = ['company_id', 'finalidade', 'ano_mes']; f = 'dados/capitalizacao_documental.parquet'; x, y = pl.read_parquet(R / f), pl.read_parquet(N / f)
p('chave e colunas', [(x.select(K).is_duplicated().sum(), x.columns == y.columns, x.height, y.height)]); j = x.join(y, on=K, how='full', suffix='_e5u', coalesce=True); cols = [k for k in x.columns if k not in K]
dif = {k: j[k].ne_missing(j[k + '_e5u']) for k in cols if x.schema[k] == y.schema.get(k)}; m = pl.DataFrame(dif).select(pl.any_horizontal(pl.all())).to_series(); z = j.filter(m)
quais = pl.DataFrame({k: v.filter(m) for k, v in dif.items()}); muda = [' '.join(k for k in quais.columns if r[k]) for r in quais.iter_rows(named=True)]
p('colunas que mudam (linhas)', [(k, int(quais[k].sum())) for k in quais.columns if quais[k].sum()])
V = ['emitidas_ON', 'emitidas_PN', 'tes_ON', 'tes_PN', 'q_ON', 'q_PN', 'doc_ON', 'doc_PN', 'tes_doc_ON', 'tes_doc_PN', 'estado_ON', 'estado_PN', 'escala_x1000_ON', 'escala_x1000_PN']
L = z.select(*K, valor_antes='me_documental', valor_depois='me_documental_e5u', *[e for k in V for e in (c(k).alias(k + '_antes'), c(k + '_e5u').alias(k + '_depois'))]).with_columns(colunas=pl.Series(muda))
usa = pl.concat_list([c(k + '_depois') for k in ('doc_ON', 'doc_PN', 'tes_doc_ON', 'tes_doc_PN')]).list.eval(pl.element().filter(pl.element().is_in(sorted(IDS)))).list.unique().list.sort().list.join(' ')
L = L.with_columns(dfp_usada=usa).join(CIA, on='company_id', how='left').join(E5S, on=K, how='left').join(E5T, on=K, how='left')
L = L.with_columns(
    atribuicao=pl.when(c('dfp_usada') != '').then(pl.lit('DFP ') + c('dfp_usada'))
      .when(c('tipo_e5s').is_not_null() & (c('valor_e5s').eq_missing(c('valor_depois')))).then(pl.lit('conversão E5s'))
      .when(c('dfp').is_not_null() & (c('ano_mes') >= c('desde'))).then(pl.lit('DFP indireta (') + c('dfp') + pl.lit(')'))
      .otherwise(pl.lit('sem atribuição')),
    efeito=pl.when(c('valor_antes').is_null() & c('valor_depois').is_not_null()).then(pl.lit('NA ganha valor')).when(c('valor_antes').is_not_null() & c('valor_depois').is_null()).then(pl.lit('valor vira NA'))
      .when(c('valor_antes').ne_missing(c('valor_depois'))).then(pl.lit('valor muda')).otherwise(pl.lit('só colunas auxiliares')),
    variacao_pct=(c('valor_depois') / c('valor_antes') - 1) * 100).sort(K)
L.write_csv(O / 'linhas_que_mudam.csv'); L.filter(c('atribuicao') == 'sem atribuição').write_csv(O / 'linhas_sem_atribuicao.csv')
p('resumo por atribuição e efeito', L.group_by('atribuicao', 'efeito').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('atribuicao', 'efeito'))
p('resumo por companhia', L.group_by('company_id', 'finalidade', 'efeito', 'atribuicao').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('variacao_pct').min().alias('min_pct'), c('variacao_pct').max().alias('max_pct')).sort('company_id', 'finalidade', 'efeito'))
fal = E5S.join(L.select(K), on=K, how='anti'); p('linhas da E5s que não aparecem aqui (deviam ser 0)', [(fal.height,)]); fal.write_csv(O / 'e5s_ausentes.csv')
p('E5t: previstas que resolvem x o que a cadeia fez', L.join(E5T.filter(c('resolve') == 'true').select(K), on=K, how='right').group_by(pl.coalesce(c('efeito'), pl.lit('não muda')).alias('efeito_na_cadeia')).len())
G = E5T.filter(c('resolve') == 'true').join(L.select(*K, 'efeito', 'valor_depois', 'atribuicao'), on=K, how='left').with_columns(dif_pct=(c('valor_depois') / c('valor_estimado') - 1) * 100)
G.write_csv(O / 'e5t_previsto_x_cadeia.csv'); p('E5t previsto x cadeia, por companhia', G.group_by('company_id').agg(pl.len(), c('valor_depois').is_not_null().sum().alias('com_valor'), c('dif_pct').min().alias('dif_min'), c('dif_pct').max().alias('dif_max')).sort('company_id'))
p('Celgpar 021393', L.filter(c('company_id') == 'BR_CVM_021393').group_by('finalidade', 'efeito', 'atribuicao').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')))
mg = j.filter(c('company_id') == 'BR_CVM_020842', c('ano_mes').is_in(['2015-12', '2016-01', '2016-02'])).select(*K, *[e for k in ['me_documental', 'emitidas_ON', 'tes_ON', 'q_ON', 'doc_ON', 'tes_doc_ON', 'estado_ON', 'escala_x1000_ON'] for e in (k, k + '_e5u')]).sort(K)
mg.write_csv(O / 'magnesita_2015_12.csv'); p('Magnesita 020842, 12/2015 a 02/2016 (antes | e5u)', mg)
for r in T.filter(~c('igual') & (c('tabela') != f)).iter_rows(named=True):
    u, w = pl.read_parquet(R / r['tabela']), pl.read_parquet(N / r['tabela'])
    if u.columns != w.columns: p('colunas diferentes ' + r['tabela'], [(set(w.columns) ^ set(u.columns),)]); continue
    e = pl.concat([u.join(w, on=u.columns, how='anti', nulls_equal=True).with_columns(lado=pl.lit('e5p')), w.join(u, on=u.columns, how='anti', nulls_equal=True).with_columns(lado=pl.lit('e5u'))])
    p(r['tabela'], e.group_by([k for k in ('company_id', 'lado') if k in e.columns]).len().sort(pl.all()))
