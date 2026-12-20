"""E5q: DFP de 31/12 (2010 a 2019) sem a quantidade de ações na entrada do e02, por companhia e ano. Só lê; nada é baixado.
Uso: e5q_faltantes.py <pacote E5p> <pasta fontes da ff3_v2_25> <staging da fase E> <saída>"""
import glob, sys, zipfile, datetime as dt
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
N, F, E, O = [Path(x) for x in sys.argv[1:5]]; O.mkdir(parents=True, exist_ok=True); B = Path('C:/motor_execucoes')
def p(t, d): print('\n###', t); [print('  ', r) for r in (d.rows(named=True) if isinstance(d, pl.DataFrame) else [d])]
emp = pl.read_parquet(N / 'camada_dados/dados/empresas_v2.parquet').select('company_id', 'company_name', 'tickers')
IV = pl.read_parquet(N / 'camada_dados/dados/indice_versoes_cvm.parquet').with_columns(c('ID_DOC').cast(pl.String))
ITR = pl.read_parquet(N / 'dados/cadeia_entradas_itr.parquet'); CAP = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet')
ANOS = list(range(2010, 2020)); g = pl.DataFrame({'ano': ANOS}, schema={'ano': pl.Int32})
# dados abertos: documento no índice (todas as versões) e presença da tabela de composição nos zips
comp = {}
for y in ANOS:
    z = next(q for q in (B / f'ff3_espelhos/round3_raw/dfp_cia_aberta_{y}.zip', Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/cvm/dfp') / f'dfp_cia_aberta_{y}.zip') if q.exists())
    comp[y] = any('composicao_capital' in n for n in zipfile.ZipFile(z).namelist())
p('zips de DFP com a tabela de composição do capital', comp)
D = IV.filter((c('doc') == 'DFP') & (c('DT_REFER').dt.month() == 12) & (c('DT_REFER').dt.day() == 31)).with_columns(ano=c('DT_REFER').dt.year().cast(pl.Int32)).filter(c('ano').is_in(ANOS)).sort('company_id', 'ano', 'versao')
p('versões com ID repetido ou sem data', {'linhas': D.height, 'ids': D['ID_DOC'].n_unique(), 'sem_data': D['DT_RECEB'].null_count()})
d = D.group_by('company_id', 'ano').agg(n_versoes=pl.len(), id_primeira=c('ID_DOC').first(), pub_primeira=c('DT_RECEB').first(), id_ultima=c('ID_DOC').last(), pub_ultima=c('DT_RECEB').last(), ids=c('ID_DOC').str.join(' '))
outra = IV.filter((c('doc') == 'DFP') & ~((c('DT_REFER').dt.month() == 12) & (c('DT_REFER').dt.day() == 31))).group_by('company_id', ano=c('DT_REFER').dt.year().cast(pl.Int32)).agg(outra_data=c('DT_REFER').max())
# exercício fora de dezembro também cobre o ano anterior (o de 31/03/2011 começou em 2010)
outra = pl.concat([outra, outra.with_columns(c('ano') - 1)]).sort('company_id', 'ano', 'outra_data').unique(['company_id', 'ano'], keep='first')
itri = IV.filter(c('doc') == 'ITR').group_by('company_id', ano=c('DT_REFER').dt.year().cast(pl.Int32)).agg(itr_no_indice=pl.len())
# entrada do e02
e = ITR.filter((c('tipo_doc') == 'DFP') & (c('data_ref').dt.month() == 12) & (c('data_ref').dt.day() == 31)).with_columns(ano=c('data_ref').dt.year().cast(pl.Int32)).filter(c('ano').is_in(ANOS))
def q(esp, col): return pl.when(c('especie') == esp).then(c(col)).is_not_null().any()
e02 = e.group_by('company_id', 'ano').agg(em_ON=(c('emitidas').filter(c('especie') == 'ON').is_not_null().any()), em_PN=(c('emitidas').filter(c('especie') == 'PN').is_not_null().any()), tes_ON=(c('tesouraria').filter(c('especie') == 'ON').is_not_null().any()), tes_PN=(c('tesouraria').filter(c('especie') == 'PN').is_not_null().any()), ids_e02=c('doc_id').unique().sort().str.join(' '))
# linhas da capitalização que podem usar a posição: de dezembro do ano a dezembro do seguinte
L = CAP.filter(c('finalidade') == 'mensal').with_columns(y=c('ano_mes').str.slice(0, 4).cast(pl.Int32), m=c('ano_mes').str.slice(5, 2).cast(pl.Int32))
us = pl.concat([L.filter(c('m') == 12).select('company_id', ano='y'), L.select('company_id', ano=c('y') - 1)]).with_columns(c('ano').cast(pl.Int32)).group_by('company_id', 'ano').agg(linhas_mensais=pl.len())
G = emp.join(g, how='cross').join(d, on=['company_id', 'ano'], how='left').join(outra, on=['company_id', 'ano'], how='left').join(itri, on=['company_id', 'ano'], how='left').join(e02, on=['company_id', 'ano'], how='left').join(us, on=['company_id', 'ano'], how='left')
G = G.with_columns(c('linhas_mensais').fill_null(0), tem=c('tes_ON') & c('tes_PN') & c('em_ON') & c('em_PN')).with_columns(c('tem').fill_null(False))
# trechos e zips do RAD e coletas do ENET já no PC
I1 = pl.read_csv(B / 'itr_dfp_versao1_rad_20261208/indice.csv', infer_schema_length=0); I2 = pl.read_csv(B / 'fre_versoes_rad_20261207/indice.csv', infer_schema_length=0)
rad = {**{i: 'rad_versao1' for i in I1.filter(c('status') == 'ok')['id_rad']}, **{i: 'rad_trechos' for i in I2.filter(c('status') == 'ok')['id_rad']}}
M = pl.concat([pl.read_csv(x, infer_schema_length=0).select('ID_DOC', 'doc', 'DT_REFER', 'status', 'bytes_zip', lote=pl.lit(Path(x).parts[-3])) for x in sorted(glob.glob(str(F / 'recuperacoes_*/composicao/manifesto_coleta.csv')))])
enet = {}
for r in M.iter_rows(named=True): enet.setdefault(r['ID_DOC'], []).append(f"{r['lote'][-4:]} {r['status']}")
nomes = {}
for ln in open(E / 'e5q/nomes_no_disco.txt', encoding='utf-8'):
    import re
    for i in re.findall(r'(?<!\d)(\d{4,6})(?=/$|\.zip$|_)', ln.strip().split('/')[-2 if ln.strip().endswith('/') else -1] + ('/' if ln.strip().endswith('/') else '')): nomes.setdefault(i, []).append(ln.strip())
ok = lambda ids: ' '.join(f'{i}:{rad[i]}' for i in (ids or '').split() if i in rad) or None
G = G.with_columns(no_rad_local=c('ids').map_elements(ok, return_dtype=pl.String), tentativa_enet=c('ids').map_elements(lambda s: ' | '.join(f'{i}: {"; ".join(enet[i])}' for i in s.split() if i in enet) or None, return_dtype=pl.String),
                   nome_no_disco=c('ids').map_elements(lambda s: ' | '.join(nomes[i][0] for i in s.split() if i in nomes) or None, return_dtype=pl.String))
G = G.with_columns(situacao=pl.when(c('tem')).then(pl.lit('tem')).when(c('ids_e02').is_not_null()).then(pl.lit('incompleta')).when(c('id_primeira').is_not_null()).then(pl.lit('b_presente_sem_composicao')).when(c('outra_data').is_not_null()).then(pl.lit('exercicio_em_outra_data')).when(c('linhas_mensais') > 0).then(pl.lit('a_ausente_dos_dados_abertos')).otherwise(pl.lit('sem_documento_e_sem_linha')))
G = G.with_columns(usada=c('linhas_mensais') > 0); G.drop('tem').write_csv(O / 'grade_companhia_ano.csv')
p('situação por ano', G.pivot(on='situacao', index='ano', values='company_id', aggregate_function='len').sort('ano').fill_null(0))
p('situação, com ou sem linha na capitalização', G.group_by('situacao', 'usada').agg(pl.len(), c('company_id').n_unique().alias('cias'), c('n_versoes').sum()).sort('situacao', 'usada'))
A = G.filter(c('situacao') == 'a_ausente_dos_dados_abertos'); A.write_csv(O / 'a_ausentes.csv'); p('a) ausentes', A.group_by('ano').agg(pl.len(), c('itr_no_indice').is_not_null().sum().alias('com_itr_no_ano')).sort('ano'))
p('a) ausentes com ITR no ano', A.filter(c('itr_no_indice').is_not_null()).select('company_id', 'company_name', 'ano', 'itr_no_indice', 'linhas_mensais').sort('company_id', 'ano'))
X = G.filter(c('situacao') == 'b_presente_sem_composicao'); X.write_csv(O / 'b_sem_composicao.csv')
p('incompletas', G.filter(c('situacao') == 'incompleta').select('company_id', 'ano', 'em_ON', 'em_PN', 'tes_ON', 'tes_PN', 'ids_e02'))
p('c) local', X.filter(c('no_rad_local').is_not_null()).select('company_id', 'ano', 'ids', 'no_rad_local'))
p('c) tentativa ENET anterior', X.filter(c('tentativa_enet').is_not_null()).select('company_id', 'ano', 'tentativa_enet'))
p('c) nome no disco', X.filter(c('nome_no_disco').is_not_null()).select('company_id', 'ano', 'nome_no_disco'))
# tamanho: zips de DFP já baixados do ENET (manifestos) e do RAD, por ano da referência
idr = IV.select(id='ID_DOC', doc2='doc', ref='DT_REFER').unique('id')
S = pl.concat([M.filter(c('status') == 'ok').select(id='ID_DOC', b=c('bytes_zip').cast(pl.Int64)), I1.select(id='id_rad', b=c('bytes').cast(pl.Int64)), I2.select(id='id_rad', b=c('bytes').cast(pl.Int64))]).unique('id').join(idr, on='id').filter((c('doc2') == 'DFP') & (c('b') > 10000)).with_columns(ano=c('ref').dt.year().cast(pl.Int32))
s = S.group_by('ano').agg(amostra=pl.len(), media_mb=c('b').mean() / 1e6, mediana_mb=c('b').median() / 1e6, p90=c('b').quantile(.9) / 1e6, maximo=c('b').max() / 1e6).sort('ano'); p('tamanho dos zips de DFP já baixados', s); s.write_csv(O / 'tamanho_por_ano.csv')
geral = S['b'].mean() / 1e6; md = dict(zip(s['ano'], s['media_mb']))
X = X.with_columns(mb=c('ano').map_elements(lambda y: md.get(y, geral), return_dtype=pl.Float64))
def tot(d, nome): p(nome, {'companhia_anos': d.height, 'cias': d['company_id'].n_unique(), 'GB_so_primeira': round(d['mb'].sum() / 1e3, 2), 'documentos_todas_versoes': d['n_versoes'].sum(), 'GB_todas': round((d['mb'] * d['n_versoes']).sum() / 1e3, 2)})
tot(X, 'b) todas'); tot(X.filter(c('usada')), 'b) com linha na capitalização')
p('b) por ano, com linha', X.filter(c('usada')).group_by('ano').agg(pl.len(), c('n_versoes').sum(), (c('mb').sum() / 1e3).alias('gb')).sort('ano'))
# linhas NA
def na(v, marca=None):
    l = pl.read_csv(E / v / 'leitura/linhas_para_leitura.csv', infer_schema_length=None, try_parse_dates=True).with_columns(c('ref').cast(pl.Date, strict=False), v=pl.lit(v))
    return l.select('v', 'company_id', 'finalidade', 'ano_mes', 'classe', 'causa', 'doc', 'ref', 'tinha_valor_r3', 'nulo')
info = CAP.select('company_id', 'finalidade', 'ano_mes', a='data_informacao') if 'data_informacao' in CAP.columns else None
H = na('e5p').join(na('e5o').select('company_id', 'finalidade', 'ano_mes', 'classe', na_na_e5o=pl.lit(True)), on=['company_id', 'finalidade', 'ano_mes', 'classe'], how='left').with_columns(c('na_na_e5o').fill_null(False)).filter(c('nulo'))
if info is None:
    H = H.with_columns(a=pl.when(c('finalidade') == 'mensal').then(c('ano_mes').str.to_date('%Y-%m', strict=False).dt.month_end()).otherwise(pl.date(c('ano_mes').str.slice(0, 4).cast(pl.Int32) + 1, 6, 30)))
else: H = H.join(info, on=['company_id', 'finalidade', 'ano_mes'])
ver = {}
for r in IV.filter(c('doc') == 'DFP').sort('versao').iter_rows(named=True): ver.setdefault((r['company_id'], r['DT_REFER']), []).append((r['DT_RECEB'], r['ID_DOC'], r['versao']))
def dfp(r):
    v = ver.get((r['company_id'], r['ref']), []); w = [x for x in v if x[0] and x[0] <= r['a']]
    return {'dfp_versoes': len(v), 'dfp_vigente_id': w[-1][1] if w else None, 'dfp_vigente_pub': w[-1][0] if w else None, 'dfp_primeira_id': v[0][1] if v else None, 'dfp_primeira_pub': v[0][0] if v else None,
            'caso': 'DFP da data já entregue' if w else 'DFP entregue depois da linha' if v else 'sem DFP nessa data no índice', 'dfp_no_pc': any(x[1] in rad or any('ok' in y for y in enet.get(x[1], [])) for x in v)}
H = pl.concat([H, pl.DataFrame([dfp(r) for r in H.iter_rows(named=True)], infer_schema_length=None)], how='horizontal'); H.write_csv(O / 'linhas_na.csv')
for nome, f in (('30 novas da E5p', ~c('na_na_e5o')), ('da E5o', c('na_na_e5o'))):
    h = H.filter(f); u = h.unique(['company_id', 'finalidade', 'ano_mes']); p(f'linhas NA {nome}', u.group_by('finalidade', 'caso').len().sort('finalidade', 'caso'))
    p(f'linhas NA {nome}, por companhia', h.group_by('company_id', 'causa', 'ref', 'caso').agg(c('finalidade').eq('mensal').sum().alias('meses_x_especie'), c('ano_mes').unique().len().alias('rotulos'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('dfp_vigente_id').unique(), c('dfp_primeira_id').first(), c('dfp_primeira_pub').first(), c('dfp_versoes').first(), c('dfp_no_pc').first()).sort('company_id', 'ref'))
j = H.filter(c('caso') == 'DFP da data já entregue'); ids = j.unique('dfp_vigente_id'); p('documentos vigentes que faltam para as linhas NA', {'n': ids.height, 'ids': ids.sort('company_id').select('company_id', 'ref', 'dfp_vigente_id', 'dfp_vigente_pub').rows()})
D.join(X.select('company_id', 'ano', 'usada', 'mb'), on=['company_id', 'ano']).join(emp, on='company_id').select('company_id', 'company_name', 'ano', 'DT_REFER', 'versao', 'DT_RECEB', 'ID_DOC', 'usada', 'mb').with_columns(afeta_linha_na=c('ID_DOC').is_in(ids['dfp_vigente_id'].to_list())).sort('company_id', 'ano', 'versao').write_csv(O / 'documentos_a_buscar.csv')
