"""E5ar: colunas não nulas das linhas em questão no e04 da _e5aq, a tesouraria mês a mês nas janelas e os quadros 17.1 e 17.2 do FRE (camada) por documento.
Só leitura. Uso: e5ar_linhas.py <pacote_e5aq> <pasta fre_versoes_rad> <saida>"""
import sys, os, glob
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
c = pl.col
P, RAD, OUT = sys.argv[1:4]
cd = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet')
LIN = [('004537', '2020-06', 'mensal'), ('016101', '2024-09', 'mensal'), ('020710', '2018-12', 'dezembro_formacao'), ('022799', '2014-12', 'dezembro_formacao'),
       ('011312', '2024-11', 'mensal'), ('011312', '2024-12', 'mensal'), ('011312', '2024-12', 'dezembro_formacao'), ('021636', '2019-12', 'dezembro_formacao'), ('080152', '2020-03', 'mensal')]
for cvm, m, f in LIN:
    r = cd.filter(c('company_id') == 'BR_CVM_' + cvm, c('ano_mes') == m, c('finalidade') == f)
    print(f'\n########## {cvm} {m} {f}: colunas não nulas e não falsas')
    for k, v in r.row(0, named=True).items():
        if v is not None and v is not False and v != 0 and v != '':
            print(f'  {k} = {v}')
TES = [('004537', '2020-03', '2020-09'), ('020710', '2018-01', '2019-03'), ('022799', '2014-01', '2015-03')]
for cvm, a, b in TES:
    print(f'\n########## {cvm}: tesouraria mês a mês ({a} a {b})')
    print(cd.filter(c('company_id') == 'BR_CVM_' + cvm, c('ano_mes').is_between(pl.lit(a), pl.lit(b))).select('ano_mes', 'finalidade', 'doc_ON', 'emitidas_ON', 'tes_ON', 'tes_doc_ON', 'tes_ref_ON', 'tes_pub_ON', 'emitidas_PN', 'tes_PN', 'tes_doc_PN', 'me_documental', 'mktcap_serie_v2', 'motivo_incerteza_tesouraria').sort('ano_mes', 'finalidade'))
cap = pl.read_parquet(P + '/camada_dados/dados/fre_capital.parquet')
aum = pl.read_parquet(P + '/camada_dados/dados/fre_aumento.parquet')
FRE = {'004537': ('2020-03-01', '2020-10-31'), '016101': ('2024-08-01', '2024-12-31'), '011312': ('2024-08-01', '2025-01-31'), '020710': ('2018-01-01', '2019-03-31'), '022799': ('2014-06-01', '2015-06-30')}
for cvm, (a, b) in FRE.items():
    cid = 'BR_CVM_' + cvm
    x = cap.filter(c('company_id') == cid, c('data_entrega').cast(pl.Utf8).is_between(pl.lit(a), pl.lit(b))).select('ID_Documento', 'Versao', 'data_entrega', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Quantidade_Acoes_Ordinarias', 'Quantidade_Acoes_Preferenciais').sort('data_entrega', 'ID_Documento', 'Tipo_Capital')
    print(f'\n########## {cvm}: FRE 17.1 entregues de {a} a {b}'); print(x)
    y = aum.filter(c('company_id') == cid, c('data_entrega').cast(pl.Utf8).is_between(pl.lit(a), pl.lit(b))).select('ID_Documento', 'data_entrega', 'Data_Deliberacao', 'Orgao_Deliberacao_Aumento', 'Data_Emissao', 'Quantidade_Acoes_Ordinarias', 'Quantidade_Acoes_Preferenciais', 'Tipo_Subscricao').unique().sort('data_entrega', 'Data_Deliberacao')
    y = y.filter(c('Data_Deliberacao').cast(pl.Utf8) >= str(int(a[:4]) - 1))
    print(f'--- {cvm}: FRE 17.2 (aumentos deliberados desde {int(a[:4]) - 1})'); print(y)
    ids = x['ID_Documento'].unique().to_list()
    print('versões no RAD em disco (fre_versoes_rad):', {i: os.path.exists(f'{RAD}/{i}.zip') for i in ids})
