"""E5ai item 4: documentos de ações da 016101 (ON) de 12/2024 a 08/2025 nas duas rodadas (acoes_docs_emitidas), com descarte e evidência.
Uso: e5ai_016101.py <pacote_r39> <pacote_e5ai> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(60)
c = pl.col
PA, PB, OUT = sys.argv[1:4]
cols = ['tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'emitidas_no_documento', 'escala_corrigida_x1000', 'descartado_por_inconsistencia', 'evidencia_exclusao', 'utilizavel_desde']
out = []
for nome, p in (('r39', PA), ('e5ai', PB)):
    e = pl.read_parquet(p + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == 'BR_CVM_016101', c('especie') == 'ON',
        c('data_ref').cast(pl.Utf8).is_between(pl.lit('2024-12-01'), pl.lit('2025-08-31'))).select(cols).sort('data_ref', 'data_pub')
    print(nome); print(e); out.append(e.with_columns(pl.lit(nome).alias('rodada')))
    for t in ('acoes_docs_descartados', 'acoes_docs_arquivados'):
        try:
            x = pl.read_parquet(f'{p}/dados/{t}.parquet').filter(c('company_id') == 'BR_CVM_016101')
            print(t, x.height); print(x.head(20))
        except Exception as ex:
            print(t, ex)
pl.concat(out, how='vertical_relaxed').write_csv(OUT + '/e5ai_016101_documentos.csv')
