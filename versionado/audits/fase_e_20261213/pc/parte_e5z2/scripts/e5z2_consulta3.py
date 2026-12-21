"""E5z2, terceira consulta: vizinhas de 011312 (2021-2022), 005983 (2020) e 009539 (2026), posições só na temporal.
Uso: e5z2_consulta3.py <controle _r27> <e5z2> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, N = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados'
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_rows(200)
DA = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
EM = pl.read_parquet(A / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
emk = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao'] if x in EM.columns]
emv = 'emitidas' if 'emitidas' in EM.columns else [x for x in EM.columns if 'emitid' in x][0]
for cid, esp, d0, d1 in (('BR_CVM_011312', 'ON', '2020-09-30', '2023-03-31'), ('BR_CVM_005983', 'ON', '2019-01-01', '2021-03-31'), ('BR_CVM_009539', 'PN', '2025-06-30', '2026-12-31')):
    x = DA.filter(c('company_id') == cid, c('especie') == esp, c('data_ref').cast(pl.String).is_between(pl.lit(d0), pl.lit(d1))).join(EM.select(*emk, c(emv).alias('emitidas')), on=emk, how='left')
    print(f'\n### {cid} {esp} {d0}..{d1}'); print(x.select('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'escala_corrigida_x1000', 'estado_tesouraria', 'emitidas').sort('data_ref', 'data_pub').filter(~((c('tipo_doc') == 'FRE_tesouraria') & c('data_pub').is_duplicated())).head(50))
