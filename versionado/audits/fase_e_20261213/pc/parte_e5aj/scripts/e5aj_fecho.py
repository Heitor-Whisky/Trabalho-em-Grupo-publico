"""E5aj (revisão): índice do IPE da 012653 (todos os formulários do art. 11 de 2024, por mês de referência) e da 016101 (atos de capital de 01/2025 a 05/2025),
linhas da 011398 em eventos_coletados_v25.csv, 016101 em fluxos_curados_2_25.csv e o último fluxo de acoes_docs_fluxos, ITR 140000/143194/147900 em trechos.csv,
e busca de PDFs por nome com 012653 ou 016101. Uso: e5aj_fecho.py <dir_ipe> <fontes_ff3> <repo> <pacote> <rad> <saida> <pasta_pdf> [...]"""
import sys, io, csv, zipfile, pathlib
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(230); pl.Config.set_fmt_str_lengths(80)
c = pl.col
IPE, FON, REPO, PK, RAD, OUT, *PDF = sys.argv[1:]
def ipe(cvm, anos):
    rows = []
    for a in anos:
        txt = zipfile.ZipFile(f'{IPE}/ipe_cia_aberta_{a}.zip').read(f'ipe_cia_aberta_{a}.csv').decode('latin1')
        rows += [r for r in csv.DictReader(io.StringIO(txt), delimiter=';') if r['Codigo_CVM'].strip().lstrip('0') == str(cvm)]
    return pl.DataFrame(rows, schema={k: pl.String for k in rows[0]}).with_columns(c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('numProtocolo'))
x = ipe(12653, [2024, 2025]).filter(c('Categoria').str.contains('art. 11'), c('Data_Referencia').is_between(pl.lit('2024-01-01'), pl.lit('2024-12-31')))
x = x.select('Data_Referencia', 'Data_Entrega', 'Tipo', 'Versao', 'numProtocolo', 'Protocolo_Entrega').sort('Data_Referencia', 'Tipo', 'Versao')
print('### 012653, art. 11, referência 2024 (todas as entregas e versões)'); print(x); x.write_csv(OUT + '/C_ipe_012653_art11_2024.csv')
y = ipe(12653, [2024]).filter(c('Data_Entrega').is_between(pl.lit('2024-03-01'), pl.lit('2024-07-31')), ~c('Categoria').str.contains('art. 11'),
                              pl.concat_str(['Tipo', 'Assunto'], ignore_nulls=True).str.to_lowercase().str.contains('bonifica|aumento|agoe|ago/e|proposta'))
y = y.select('Data_Entrega', 'Categoria', 'Tipo', 'Assunto', 'Versao', 'numProtocolo'); print('\n### 012653, atos 03 a 07/2024'); print(y); y.write_csv(OUT + '/C_ipe_012653_atos.csv')
g = ipe(16101, [2025]).filter(c('Data_Entrega').is_between(pl.lit('2025-01-01'), pl.lit('2025-05-15')),
                              pl.concat_str(['Categoria', 'Tipo', 'Especie', 'Assunto'], ignore_nulls=True).str.to_lowercase().str.contains('capital|emiss|convers|debênt|grupamento|aument'))
g = g.select('Data_Entrega', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'numProtocolo'); print('\n### 016101, atos de capital 01 a 05/2025'); print(g); g.write_csv(OUT + '/D_ipe_016101_atos_2025.csv')
arq = pathlib.Path(FON) / 'recuperacoes_v25' / 'eventos' / 'eventos_coletados_v25.csv'
e = pl.read_csv(arq, infer_schema_length=0); col = 'company_id' if 'company_id' in e.columns else e.columns[0]
print('\n###', arq, e.columns); e = e.filter(pl.any_horizontal([c(k).str.contains('011398|TIBR') for k in e.columns]))
for r in e.iter_rows(named=True):
    print(r)
e.write_csv(OUT + '/A_eventos_coletados_011398.csv')
f = pl.read_csv(REPO + '/versionado/insumos/ff3/fluxos_curados_2_25.csv', infer_schema_length=0)
print('\n### fluxos_curados_2_25.csv, 016101:', f.filter(c('company_id') == 'BR_CVM_016101').height); print(f.filter(c('company_id') == 'BR_CVM_016101').select('especie', 'data_fluxo', 'delta_fre', 'numProtocolo'))
a = pl.read_parquet(PK + '/dados/acoes_docs_fluxos.parquet').filter(c('company_id') == 'BR_CVM_016101')
print('acoes_docs_fluxos 016101: linhas', a.height, '| última data', a['data'].max(), '| último doc', a.sort('data')['doc_id'][-1])
t = {r['id_rad']: r for r in csv.DictReader(open(RAD + '/trechos.csv', encoding='utf-8'))}
for i in ('140000', '143194', '147900', '145879', '147220'):
    r = t.get(i); print('trechos.csv', i, '->', (r['tipo_doc'], r['data_entrega_lista'], r['n_trechos'], list(eval(r['trechos_sha256'].replace('null', 'None')).keys())[:6]) if r else 'ausente')
print('\n### PDFs por nome (012653 ou 016101), pastas:', PDF)
for d in PDF:
    for p in pathlib.Path(d).rglob('*'):
        if p.is_file() and ('012653' in p.name or '016101' in p.name or '12653' in p.name or '16101' in p.name):
            print(p)
