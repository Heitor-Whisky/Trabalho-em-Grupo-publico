"""E5ab: olhar a semântica dos eventos e das colunas da linha. Uso: <pacote>"""
import sys; from pathlib import Path
import polars as pl; c = pl.col; sys.stdout.reconfigure(encoding='utf-8')
D = Path(sys.argv[1]) / 'dados'
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_cols(30)
e = pl.read_parquet(D / 'eventos_ledger.parquet'); print(e.columns)
print(e.group_by('label').agg(pl.len().alias('n'), c('razao').min().alias('mn'), c('razao').median().alias('md'), c('razao').max().alias('mx')))
L = pl.read_parquet(D / 'capitalizacao_documental.parquet')
print(L.filter(c('company_id') == 'BR_CVM_011312', c('ano_mes').is_in(['2021-06', '2022-01', '2023-02'])).select('ano_mes', 'finalidade', 'd', 'a', 'emitidas_ON', 'doc_ON', 'tipo_doc_ON', 'ref_ON', 'tes_ON', 'tes_doc_ON', 'tes_ref_ON', 'n_eventos_ON', 'escala_x1000_ON', 'emitidas_PN', 'tes_PN', 'tes_doc_PN'))
for t in ('acoes_docs_emitidas_temporal', 'acoes_docs_tesouraria_temporal'):
    print(t, pl.read_parquet(D / f'{t}.parquet').columns)
print(L['finalidade'].value_counts())
