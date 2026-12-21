"""E5z2: compara a saída do PR 129 (três chaves da tesouraria conferida pelas vizinhas) com a E5y3 (controle = código da master).
Uso: e5z2_comparar.py <controle e5y3> <e5z2> <saída>
(a) posições com conferencia_tesouraria_vizinhos não nula, por regra e tipo; na temporal; (b) linhas que mudam (>0,01%) ou viram NA, por companhia;
(c) os 16 casos lidos na E5z; (d) posições e linhas que mudam fora da lista; (4) FRE para leitura 'mesmo_saldo_na_outra_especie' na 024112 e na 012653."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, N, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(330); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(48)
def p(t, x): print('\n###', t); print(x)
CASOS = ['006505', '019615', '011312', '002429', '006173', '022349', '023507', '024112', '012653', '002453', '008656', '011258', '019569', '014826', '019909', '027910', '013986']
CASOS = [f'BR_CVM_{x}' for x in CASOS]
# tabelas
iguais, dif = 0, []
for f in sorted(A.glob('*.parquet')):
    g = N / f.name
    if not g.exists(): dif.append((f.name, 'falta')); continue
    a, b = pl.read_parquet(f), pl.read_parquet(g)
    if a.columns == b.columns and a.equals(b): iguais += 1; continue
    try: fo = a.columns == b.columns and a.sort(a.columns).equals(b.sort(b.columns))
    except Exception: fo = False
    dif.append((f.name, f'ordem' if fo else f'conteúdo {a.height}->{b.height}', sorted(set(b.columns) - set(a.columns))))
p(f'tabelas: iguais {iguais}, diferentes {len(dif)}', pl.DataFrame([{'tabela': d[0], 'diferenca': d[1], 'colunas_novas': ','.join(d[2]) if len(d) > 2 else ''} for d in dif]))
# (a)
TN = pl.read_parquet(N / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
TA = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
conf = TN.filter(c('conferencia_tesouraria_vizinhos').is_not_null())
J = conf.join(TA.select(*K, c('tesouraria').alias('tes_ctl'), c('estado_tesouraria').alias('estado_ctl'), c('escala_corrigida_x1000').alias('x1000_ctl')), on=K, how='left')
J.select(*K, 'data_pub', 'tes_ctl', 'tesouraria', 'x1000_ctl', 'escala_corrigida_x1000', 'estado_ctl', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos').sort('company_id', 'data_ref').write_csv(O / 'a_posicoes_conferidas.csv')
p(f'(a) posições com conferencia_tesouraria_vizinhos: {conf.height}, cias {conf["company_id"].n_unique()}', conf.group_by('conferencia_tesouraria_vizinhos', 'tipo_doc').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('conferencia_tesouraria_vizinhos'))
TT = pl.read_parquet(N / 'acoes_docs_tesouraria_temporal.parquet')
if 'conferencia_tesouraria_vizinhos' in TT.columns:
    tt = TT.filter(c('conferencia_tesouraria_vizinhos').is_not_null())
    p(f'(a) temporal: {tt.height} linhas, docs {tt.select("company_id", "doc_id").n_unique()}, cias {tt["company_id"].n_unique()}', tt.group_by('conferencia_tesouraria_vizinhos').agg(pl.len(), c('company_id').n_unique().alias('cias'), pl.struct('company_id', 'doc_id').n_unique().alias('docs')))
else:
    print('temporal sem a coluna; colunas:', TT.columns)
p('(a) todas as posições conferidas', J.select(*K, 'data_pub', 'tes_ctl', 'tesouraria', 'x1000_ctl', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos').sort('company_id', 'data_ref'))
# posições que mudam (qualquer coluna-chave de valor)
PM = TA.join(TN, on=K, how='full', suffix='_n', coalesce=True).filter(~c('tesouraria').eq_missing(c('tesouraria_n')) | ~c('estado_tesouraria').eq_missing(c('estado_tesouraria_n')))
p(f'posições de tesouraria que mudam: {PM.height}, cias {PM["company_id"].n_unique()}', PM.group_by('estado_tesouraria_n').agg(pl.len(), c('company_id').n_unique().alias('cias')))
# (b)
CA = pl.read_parquet(A / 'capitalizacao_documental.parquet'); CN = pl.read_parquet(N / 'capitalizacao_documental.parquet')
KL = ['company_id', 'finalidade', 'ano_mes']
print('colunas capitalizacao novas:', sorted(set(CN.columns) - set(CA.columns)))
cols = [x for x in ['me_documental', 'emitidas_ON', 'tes_ON', 'tes_doc_ON', 'emitidas_PN', 'tes_PN', 'tes_doc_PN'] if x in CA.columns]
causa = [x for x in CN.columns if 'causa' in x.lower() or 'motivo' in x.lower()]
L = CA.select(*KL, *cols).join(CN.select(*KL, *cols, *causa), on=KL, how='full', suffix='_n', coalesce=True)
L = L.with_columns(var=(c('me_documental_n') / c('me_documental') - 1) * 100,
                   efeito=pl.when(c('me_documental').is_not_null() & c('me_documental_n').is_null()).then(pl.lit('vira NA'))
                   .when(c('me_documental').is_null() & c('me_documental_n').is_not_null()).then(pl.lit('ganha valor'))
                   .when(((c('me_documental_n') / c('me_documental') - 1).abs() > 1e-4)).then(pl.lit('valor muda > 0,01%'))
                   .when(~c('tes_ON').eq_missing(c('tes_ON_n')) | ~c('tes_PN').eq_missing(c('tes_PN_n'))).then(pl.lit('tesouraria muda, valor <= 0,01%')).otherwise(None))
M = L.filter(c('efeito').is_not_null()).sort(*KL)
M.write_csv(O / 'b_linhas_que_mudam.csv')
p(f'(b) linhas que mudam: {M.height}, cias {M["company_id"].n_unique()}', M.group_by('efeito').agg(pl.len(), c('company_id').n_unique().alias('cias')))
p('(b) por companhia', M.group_by('company_id', 'efeito').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('var').min().round(3).alias('var_min'), c('var').max().round(3).alias('var_max')).sort('company_id', 'efeito'))
if causa:
    p('(b) causa das que viram NA', M.filter(c('efeito') == 'vira NA').group_by(*causa).agg(pl.len(), c('company_id').n_unique().alias('cias')))
# (c)
for cid in CASOS:
    p(f'(c) {cid} posições conferidas', J.filter(c('company_id') == cid).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tes_ctl', 'tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos').sort('data_ref', 'especie'))
    p(f'(c) {cid} posições que mudam', PM.filter(c('company_id') == cid).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'tesouraria', 'tesouraria_n', 'estado_tesouraria', 'estado_tesouraria_n').sort('data_ref', 'especie'))
    p(f'(c) {cid} linhas que mudam', M.filter(c('company_id') == cid).select('finalidade', 'ano_mes', 'efeito', 'var', 'me_documental', 'me_documental_n', 'tes_ON', 'tes_ON_n', 'tes_PN', 'tes_PN_n', *[x for x in causa])) 
# (d)
fora = J.filter(~c('company_id').is_in(CASOS))
p(f'(d) posições conferidas fora da lista: {fora.height}, cias {fora["company_id"].n_unique()}', fora.select(*K, 'data_pub', 'tes_ctl', 'tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos').sort('company_id', 'data_ref'))
Mf = M.filter(~c('company_id').is_in(CASOS))
p(f'(d) linhas que mudam fora da lista: {Mf.height}, cias {Mf["company_id"].n_unique()}', Mf.group_by('company_id', 'efeito').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('var').min().round(3).alias('var_min'), c('var').max().round(3).alias('var_max')).sort('company_id'))
amostra = fora.select('company_id').unique().sort('company_id').head(15)['company_id'].to_list()
TALL = TA.filter(c('company_id').is_in(amostra))
for cid in amostra:
    for r in fora.filter(c('company_id') == cid).iter_rows(named=True):
        viz = TALL.filter(c('company_id') == cid, c('especie') == r['especie'], (c('data_ref') - r['data_ref']).dt.total_days().abs() <= 400, c('tesouraria').is_not_null())
        p(f"(d) amostra {cid} {r['especie']} {r['tipo_doc']} {r['doc_id']} {r['data_ref']}: {r['tes_ctl']} -> {r['tesouraria']} ({r['conferencia_tesouraria_vizinhos']}); vizinhas no controle",
          viz.select('tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tesouraria', 'escala_corrigida_x1000', 'estado_tesouraria').unique().sort('data_ref', 'data_pub').head(25))
# (4)
for nome, X in (('controle', A), ('e5z2', N)):
    F = pl.read_parquet(X / 'acoes_docs_tesouraria_fre_para_leitura.parquet')
    f = F.filter(c('causa_leitura') == 'mesmo_saldo_na_outra_especie')
    p(f'(4) {nome}: mesmo_saldo_na_outra_especie {f.height} linhas, cias {f["company_id"].n_unique()}', f.group_by('company_id', 'especie', 'data_ref').agg(pl.len()).sort('company_id', 'data_ref'))
# chave nova: TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA
NOVA = 'indeterminada_acima_de_10pct_sem_documento_que_confirme'
nv = J.filter(c('conferencia_tesouraria_vizinhos') == NOVA)
p(f'(nova) posições com {NOVA}: {nv.height}, cias {nv["company_id"].n_unique()}', nv.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tes_ctl', 'tesouraria').sort('company_id', 'data_ref'))
if 'conferencia_tesouraria_vizinhos' in TT.columns:
    tk = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref'] if x in TT.columns]
    alvo = nv.select('company_id', 'especie', 'tipo_doc', c('doc_id').cast(pl.String)).unique()
    TTs = TT.with_columns(c('doc_id').cast(pl.String)).join(alvo, on=['company_id', 'especie', 'tipo_doc', 'doc_id'])
    sc = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos'] if x in TTs.columns]
    TTs.select(sc).sort('company_id', 'doc_id', 'estado_desde').write_csv(O / 'nova_temporal.csv')
    p('(nova) na temporal: estados de cada posição pelo corte (NA até quando)', TTs.select(sc).sort('company_id', 'doc_id', 'estado_desde'))
if causa:
    for cc in causa:
        x = M.filter(c(cc).cast(pl.String).str.contains('acima_de_10pct'))
        p(f'(nova) linhas cuja causa ({cc}) é a chave nova: {x.height}, cias {x["company_id"].n_unique()}', x.group_by('company_id', 'efeito').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id'))
cn = [x for x in CN.columns if x not in CA.columns]
p('colunas novas da capitalização e valores com a chave nova', pl.DataFrame({'col': cn}) if cn else pl.DataFrame({'col': ['(nenhuma)']}))
for col in CN.columns:
    if CN[col].dtype == pl.String:
        try: n = CN.filter(c(col).str.contains('acima_de_10pct')).height
        except Exception: n = 0
        if n: print('coluna com a causa nova:', col, n)
