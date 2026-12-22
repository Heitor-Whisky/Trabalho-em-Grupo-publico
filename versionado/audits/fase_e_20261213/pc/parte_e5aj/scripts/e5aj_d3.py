"""E5aj D (fecho) e D3: composição do capital da DFP 2024 da 016101 (entre o ITR de 30/09/2024 e o de 31/03/2025) e o quadro 17.1 dos FRE 146498 (XML do RAD,
sha256 conferido contra trechos.csv) e 147220 (zip de dados abertos do FRE 2024, sha256 do membro). Uso: e5aj_d3.py <dir_dfp> <saidas_e5aj>"""
import sys, io, zipfile, hashlib
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_cols(20)
c = pl.col
DFP, OUT = sys.argv[1:3]
for a in (2024, 2025):
    z = zipfile.ZipFile(f'{DFP}/dfp_cia_aberta_{a}.zip')
    rd = lambda n: pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0)
    ix = rd(f'dfp_cia_aberta_{a}.csv').filter(c('CD_CVM').cast(pl.Int64) == 16101)
    cp = rd(f'dfp_cia_aberta_composicao_capital_{a}.csv').join(ix.select('CNPJ_CIA', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB'), on=['CNPJ_CIA', 'DT_REFER', 'VERSAO'], how='inner')
    print(f'DFP {a}:'); print(cp.drop('CNPJ_CIA', 'DENOM_CIA'))
r = pl.read_csv(OUT + '/D_rad_17_1_016101.csv', infer_schema_length=0).filter(c('doc_id') == '146498', c('trecho_literal').str.contains('Capital Emitido'))
z = pl.read_csv(OUT + '/D_fre_zip_capital_016101.csv', infer_schema_length=0).filter(c('ID_Documento') == '147220', c('Tipo_Capital') == 'Capital Emitido')
lin = [{'doc_id': x['doc_id'], 'entrega': x['entrega'], 'fonte': 'RAD ' + x['arquivo'], 'sha256': x['sha256_xml'], 'trecho_literal': x['trecho_literal']} for x in r.iter_rows(named=True)]
for x in z.iter_rows(named=True):
    lin.append({'doc_id': '147220', 'entrega': None, 'fonte': 'zip FRE dados abertos ' + x['membro_zip'], 'sha256': x['sha256_membro'],
                'trecho_literal': ';'.join(f'{k}={x[k]}' for k in ('CNPJ_Companhia', 'Data_Referencia', 'Versao', 'ID_Documento', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Valor_Capital', 'Quantidade_Acoes_Ordinarias', 'Quantidade_Acoes_Preferenciais', 'Quantidade_Total_Acoes'))})
d = pl.DataFrame(lin, schema={k: pl.String for k in ('doc_id', 'entrega', 'fonte', 'sha256', 'trecho_literal')})
for x in d.iter_rows(named=True):
    print(x)
d.write_csv(OUT + '/D3_17_1_146498_147220.csv')
