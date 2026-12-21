"""E5aa passo 5 pela rota dos pacotes: para cada posição, o FRE mais próximo entregue a até 400 dias, pela lista do RAD (trechos.csv, com zip_bytes)
ou pelo índice dos dados abertos (todas as versões); tamanho pelo zip_bytes do RAD ou, se o FRE não está na coleta, pela média dos FRE da mesma companhia
(ou da coleta toda). Também: zeros do 15.1 com e sem data, e a 002429 de 2019 a 2021 (versões fora dos dados abertos). Uso: <saídas> <RAD> <fre_capital>"""
import sys, io, csv, json, re, zipfile; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; csv.field_size_limit(10**9); O, RAD, F = (Path(x) for x in sys.argv[1:4])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_cols(30)
pos = pl.read_csv(O / 'p2_posicoes.csv', infer_schema_length=0).with_columns(c('data_ref').str.to_date())
alvo = set(pos['company_id']) | {'BR_CVM_002429'}
rad = []
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE': continue
    for cd in {int(k[:6]) for k in json.loads(r['trechos_sha256'] or '{}') if re.match(r'^\d{18}\.', k)}:
        cid = f'BR_CVM_{cd:06d}'
        if cid in alvo: rad.append({'company_id': cid, 'id_doc': r['id_rad'], 'zip_bytes': int(r['zip_bytes'] or 0)})
rad = pl.DataFrame(rad).unique()
media_cia = rad.group_by('company_id').agg(c('zip_bytes').mean().alias('media_cia')); media = rad['zip_bytes'].mean()
idx = []
for zp in sorted(F.glob('fre_cia_aberta_20??.zip')):
    s = zipfile.ZipFile(zp).read(f'fre_cia_aberta_{zp.stem[-4:]}.csv').decode('latin-1')
    for r in csv.DictReader(io.StringIO(s), delimiter=';'):
        if r['CD_CVM'].isdigit() and f"BR_CVM_{int(r['CD_CVM']):06d}" in alvo:
            idx.append({'company_id': f"BR_CVM_{int(r['CD_CVM']):06d}", 'id_doc': r['ID_DOC'], 'versao': r['VERSAO'], 'dt_refer': r['DT_REFER'], 'entregue': r['DT_RECEB']})
idx = pl.DataFrame(idx).unique().with_columns(c('entregue').str.to_date())
idx = idx.join(rad, on=['company_id', 'id_doc'], how='left').join(media_cia, on='company_id', how='left').with_columns(
    na_coleta_rad=c('zip_bytes').is_not_null(), mb=(pl.coalesce(c('zip_bytes'), c('media_cia'), pl.lit(media)) / 1e6).round(1),
    tamanho=pl.when(c('zip_bytes').is_not_null()).then(pl.lit('zip_bytes_do_RAD')).when(c('media_cia').is_not_null()).then(pl.lit('media_da_companhia')).otherwise(pl.lit('media_da_coleta')))
cand = pos.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref').join(idx, on='company_id').with_columns(dias=(c('entregue') - c('data_ref')).dt.total_days()).filter(c('dias').abs() <= 400)
mais = cand.with_columns(ad=c('dias').abs()).sort('ad', 'entregue').group_by('company_id', 'especie', 'doc_id').first().sort('company_id', 'data_ref', 'especie')
print(f'### passo 5, rota dos pacotes: {pos.height} posições, nenhuma com pacote no PC; com FRE a até 400 dias: {mais.height}; sem nenhum: {pos.height - mais.height}')
print(mais.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'id_doc', 'versao', 'entregue', 'dias', 'na_coleta_rad', 'mb', 'tamanho'))
d = mais.select('id_doc', 'mb', 'na_coleta_rad').unique()
print('documentos distintos:', d.height, '| MB aproximados:', round(d['mb'].sum(), 1), '| na coleta do RAD:', d['na_coleta_rad'].sum())
sem = pos.join(mais.select('company_id', 'especie', 'doc_id'), on=['company_id', 'especie', 'doc_id'], how='anti').group_by('company_id').len(); print('sem FRE a 400 dias:'); print(sem)
mais.write_csv(O / 'p5_pacotes_a_baixar.csv')
g = idx.filter(c('company_id') == 'BR_CVM_002429', c('dt_refer').str.slice(0, 4).is_in(['2019', '2020', '2021'])).sort('entregue')
print('\n### 002429: versões do FRE 2019 a 2021 (o 15.1 dos dados abertos é só da última de cada ano)'); print(g.select('id_doc', 'versao', 'dt_refer', 'entregue', 'na_coleta_rad', 'mb', 'tamanho'))
print('versões fora dos dados abertos:', g.height - 3, '| MB aproximados para todas:', round(g['mb'].sum(), 1)); g.write_csv(O / 'p6_002429_versoes.csv')
z = pl.read_csv(O / 'p_15_1_dados_abertos.csv', infer_schema_length=0).filter(c('situacao') == 'lido')
lei = pl.read_csv(O / 'p4_15_1_por_posicao.csv', infer_schema_length=0).filter(c('bate') == 'fre_zero').select('id_doc', 'especie').unique()
zz = z.join(lei, on=['id_doc', 'especie'])
print('\n### zeros do 15.1 usados na leitura das posições:', zz.height, '| com data de última alteração:', zz.filter(c('data_ultima_alteracao') != '').height, '| com data de composição do capital:', zz.filter(c('data_composicao_capital') != '').height)
print(zz.select('company_id', 'especie', 'id_doc', 'versao', 'entregue', 'quantidade', 'total_classe', 'data_ultima_alteracao', 'data_composicao_capital'))
