"""E5v: das posições com referência efetiva diferente, as que têm BASE diferente de fato (pre/indeterminada x pos), e as linhas da capitalização que usam essas tesourarias.
Uso: e5v_refinar.py <saidas>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; O = Path(sys.argv[1])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(60)
for r in ['e5u', 'e5p']:
    d = pl.read_csv(O / f'docs_bases_diferentes_{r}.csv', infer_schema_length=0).with_columns(
        bt=pl.when(c('base_tesouraria') == 'pos_evento').then(pl.lit('pos')).otherwise(pl.lit('pre')),
        be=pl.when(c('base_do_documento') == 'pos_evento').then(pl.lit('pos')).otherwise(pl.lit('pre')))
    x = d.filter(c('bt') != c('be')); x.write_csv(O / f'docs_base_trocada_{r}.csv')
    print(f'\n### {r}: base diferente de fato: posições {x.height}, documentos {x.select("company_id", "doc_id", "versao").n_unique()}, cias {x["company_id"].n_unique()}')
    print(x.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria', 'data_ref_efetiva', 'ln_tes_base_pre', 'ln_tes_base_pos', 'emitidas', 'base_do_documento', 'ref_ef_emit', 'ln_base_pre', 'ln_base_pos'))
    L = pl.read_csv(O / f'linhas_com_tes_desses_docs_{r}.csv', infer_schema_length=0)
    y = L.join(x.select('company_id', 'especie', c('doc_id').alias('tes_doc')).unique(), on=['company_id', 'especie', 'tes_doc']); y.write_csv(O / f'linhas_base_trocada_{r}.csv')
    print(f'### {r}: linhas com tesouraria desses documentos'); print(y.group_by('finalidade', 'mesmo_doc').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort(pl.all()))
    print(y.group_by('company_id', 'especie', 'tes_doc').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort(pl.all()))
