"""E5ag, terceira leitura: eventos das companhias do item A e os documentos do candidato do item C. Uso: e5ag_ler3.py <pacote>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250)
c = pl.col
PB = sys.argv[1]
EV = pl.read_parquet(f'{PB}/dados/eventos_ledger.parquet')
EM = pl.read_parquet(f'{PB}/dados/acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.Utf8))
for co in ['BR_CVM_013854', 'BR_CVM_020060', 'BR_CVM_021636', 'BR_CVM_025399', 'BR_CVM_013765', 'BR_CVM_012572', 'BR_CVM_011320']:
    print('---', co); print(EV.filter(c('company_id') == co).select('especie', 'data_ex', 'razao', 'label'))
print(EM.filter((c('company_id') == 'BR_CVM_012572') & c('data_ref').dt.year().is_between(2019, 2020)).sort('data_ref').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia'))
print(EM.filter((c('company_id') == 'BR_CVM_021636') & c('data_ref').dt.year().is_between(2019, 2021)).sort('data_ref').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia'))
print(EM.filter((c('company_id') == 'BR_CVM_025399') & c('data_ref').dt.year().is_between(2020, 2021)).sort('data_ref').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'descartado_por_inconsistencia'))
