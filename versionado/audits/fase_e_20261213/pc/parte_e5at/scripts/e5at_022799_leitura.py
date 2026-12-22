"""E5at, leitura à parte: 022799, ato do conselho de 30/08/2013 no índice do IPE (protocolo, assunto, entrega) e as linhas de 08/2013 a 04/2014 no pacote dado.
Uso: e5at_022799_leitura.py <pasta dos zips do IPE> <pacote>"""
import sys, io, zipfile
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(90); pl.Config.set_fmt_float("full")
c = pl.col; Z, P = sys.argv[1:3]
fr = []
for ano in (2013, 2014):
    with zipfile.ZipFile(f'{Z}/ipe_cia_aberta_{ano}.zip') as z:
        for n in z.namelist():
            fr.append(pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True))
ipe = pl.concat(fr, how='diagonal_relaxed').unique().with_columns(c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('protocolo'))
x = ipe.filter(c('Codigo_CVM').cast(pl.Int64) == 22799, c('Data_Referencia').str.slice(0, 7).is_in(['2013-08', '2013-09']) | c('Data_Entrega').str.slice(0, 7).is_in(['2013-08', '2013-09']))
print(x.filter(c('protocolo').is_in(['392195', '392202'])).select('protocolo', 'Protocolo_Entrega', 'Versao', 'Assunto', 'Data_Referencia', 'Data_Entrega').rows()); print(x.select('protocolo', 'Versao', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Data_Referencia', 'Data_Entrega', 'Tipo_Apresentacao').sort('Data_Entrega', 'protocolo'))
print('colunas do índice:', ipe.columns)
d = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_022799', c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2013-08'), pl.lit('2014-05')))
print(d.select('ano_mes', 'finalidade', 'a', 'emitidas_ON', 'doc_ON', 'tipo_doc_ON', 'versao_ON', 'ref_ON', 'pub_ON', 'tes_ON', 'q_ON', 'me_documental', 'mktcap_serie_v2', 'leitura_corrigida_data_prova').sort('finalidade', 'ano_mes'))
