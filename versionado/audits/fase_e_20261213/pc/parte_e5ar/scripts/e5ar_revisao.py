"""E5ar, revisão: números citados no LEIA_ME que faltavam sair de script. Só leitura.
1) 021636: documentos de emitidas por espécie publicados de 11/2018 a 06/2020 (dados/acoes_docs_emitidas);
2) 022799: linhas mensais e de formação com 11.655.683 ON, documento e efeito de contar 11.787.203;
3) 004537 06/2020: tesouraria da versão 1 sobre as emitidas e circulação ON nas duas versões;
4) 020710 12/2018: emitidas do FRE da tesouraria menos as da linha;
5) 016101 e 011312: quantidade implícita na série (mktcap_serie_v2 / preço) mês a mês;
6) protocolos do IPE citados, do índice completo (zips da CVM), com o PDF no disco ou não.
Uso: e5ar_revisao.py <pacote_e5aq> <pasta dos zips do IPE> <C:/motor_execucoes> <saida>"""
import sys, io, os, re, glob, zipfile
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(90)
c = pl.col
P, Z, MOT, OUT = sys.argv[1:5]
cd = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet')
em = pl.read_parquet(P + '/dados/acoes_docs_emitidas.parquet')
print('### 1. 021636: documentos de emitidas publicados de 2018-11-01 a 2020-06-30')
print(em.filter(c('company_id') == 'BR_CVM_021636', c('data_pub').is_between(pl.date(2018, 11, 1), pl.date(2020, 6, 30))).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas').sort('data_pub', 'especie'))
print('\n### 2. 022799: linhas com 11.655.683 ON emitidas')
x = cd.filter(c('company_id') == 'BR_CVM_022799', c('emitidas_ON') == 11655683).select('ano_mes', 'finalidade', 'doc_ON', 'tipo_doc_ON', 'ref_ON', 'pub_ON', 'tes_ON', 'p_ON', 'me_documental', 'mktcap_serie_v2')
x = x.with_columns(((11787203 - c('tes_ON')) * c('p_ON')).alias('me_com_11787203')).with_columns((c('me_com_11787203') / c('me_documental') - 1).alias('efeito')).sort('ano_mes', 'finalidade')
print(x)
print('documentos com 11.655.683 ON:', em.filter(c('company_id') == 'BR_CVM_022799', c('especie') == 'ON', c('emitidas') == 11655683).select('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub').sort('data_pub').rows())
print('\n### 3. 004537 06/2020')
r = cd.filter(c('company_id') == 'BR_CVM_004537', c('ano_mes') == '2020-06', c('finalidade') == 'mensal').row(0, named=True)
print('tesouraria PN da versão 1 / emitidas PN:', 7350361 / 11926570, '| circulação ON, versão 1:', 8174413 - 582361, '| versão 2:', 8174413 - 23100, '| razão:', (8174413 - 23100) / (8174413 - 582361) - 1)
print('a (data da informação) da linha:', r['a'], '| versão 2 entregue em 2020-07-09')
print('\n### 4. 020710 12/2018: emitidas do FRE 85152 (14/06/2019) menos as da linha (FRE 79806):', 38990248 - 38074958, '| tesouraria:', 1218772)
print('\n### 5. quantidade implícita na série (mktcap_serie_v2 / preço da única espécie)')
for cvm, a, b, col in (('016101', '2024-03', '2025-01', 'p_ON'),):
    print(cd.filter(c('company_id') == 'BR_CVM_' + cvm, c('finalidade') == 'mensal', c('ano_mes').is_between(pl.lit(a), pl.lit(b))).select('ano_mes', col, 'circ_ON', 'mktcap_serie_v2', (c('mktcap_serie_v2') / c(col)).alias('q_implicita_serie')).sort('ano_mes'))
CIT = {21636: ['748234', '754665'], 4537: [], 16101: ['1283905', '1283907', '1284554'], 11312: ['1295400', '1297911', '1297917', '1301328'], 80152: ['746529', '929905']}
fr = []
for y in (2020, 2021, 2024):
    with zipfile.ZipFile(f'{Z}/ipe_cia_aberta_{y}.zip') as z:
        for n in z.namelist():
            fr.append(pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True))
ipe = pl.concat(fr, how='diagonal_relaxed').unique().with_columns(c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('protocolo'), c('Codigo_CVM').cast(pl.Int64, strict=False).alias('cvm'))
todos = [p for ps in CIT.values() for p in ps]
disco = {os.path.splitext(os.path.basename(f))[0] for p in glob.glob(MOT + '/*') if re.search(r'ipe_|atos_|ff3_leituras_|ff3_documentos', os.path.basename(p)) for f in glob.glob(p + '/**/*', recursive=True)}
y = ipe.filter(c('protocolo').is_in(todos)).select(c('cvm').cast(pl.Utf8).str.zfill(6).alias('companhia'), 'protocolo', c('Data_Entrega').alias('entrega'), 'Data_Referencia', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Versao')
y = y.with_columns(c('protocolo').is_in(list(disco)).alias('no_disco')).sort('companhia', 'entrega', 'protocolo')
y.write_csv(OUT + '/e5ar_protocolos_citados.csv')
print('\n### 6. protocolos citados'); print(y.select('companhia', 'protocolo', 'entrega', 'Categoria', 'Assunto', 'no_disco'))
print('não achados no índice:', sorted(set(todos) - set(y['protocolo'].to_list())))
