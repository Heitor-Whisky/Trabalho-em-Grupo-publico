"""E5v: posições de tesouraria/emitidas da Magnesita (020842) nos documentos 51710, 53954 e 57747 na _e5u, e de onde vem o 57747.
Uso: e5v_docs_magnesita.py <pacote>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; B = Path(sys.argv[1]) / 'dados'
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(25); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(40)
IDS = ['51710', '53954', '57747']
for t in ['acoes_docs_tesouraria', 'acoes_docs_emitidas']:
    d = pl.read_parquet(B / f'{t}.parquet').filter(c('company_id') == 'BR_CVM_020842', c('doc_id').is_in(IDS))
    cols = [x for x in ['especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'emitidas', 'escala_corrigida_x1000', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva', 'ln_tes_base_pre', 'ln_tes_base_pos', 'base_do_documento', 'ano_fre', 'tipo_capital'] if x in d.columns]
    print('\n###', t); print(d.filter(c('especie') == 'ON').select(cols).sort('doc_id', 'data_ref'))
for f in sorted(B.glob('*.parquet')):
    s = pl.read_parquet_schema(f)
    k = [x for x in s if x in ('doc_id', 'id_doc', 'ID_DOC', 'id_documento')]
    if 'company_id' not in s or not k: continue
    d = pl.read_parquet(f, columns=['company_id', k[0]]).filter(c('company_id') == 'BR_CVM_020842', c(k[0]).cast(pl.String) == '57747')
    if d.height: print('57747 aparece em', f.name, d.height)
