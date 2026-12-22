"""016705, espécie PN: estados da cadeia de emitidas no corte 2023-10-31 (acoes_docs_emitidas_temporal) e a tabela principal (acoes_docs_emitidas), na ordem da triagem."""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_fmt_str_lengths(60)
c = pl.col; PB = sys.argv[1]; CID = 'BR_CVM_016705'
te = pl.read_parquet(PB + '/dados/acoes_docs_emitidas_temporal.parquet')
print('colunas temporal:', te.columns)
t = te.filter(c('company_id') == CID)
print('linhas 016705 no temporal:', t.height, t['especie'].value_counts().to_dicts())
em = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet')
print('colunas emitidas:', em.columns)
m = em.filter(c('company_id') == CID, c('especie') == 'PN').sort('company_id', 'especie', 'data_pub', 'data_ref', 'tipo_doc', 'doc_id', 'versao')
cols = [k for k in ('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'emitidas', 'q_normalizada', 'descartado_por_inconsistencia', 'evidencia_exclusao',
                    'ln_razao_anterior', 'ln_razao_proximo', 'data_autorizacao_17_1', 'estado_emitidas', 'base_do_documento') if k in m.columns]
print('\nprincipal (todos os documentos), PN:'); print(m.select(cols))
print('\ntemporal, PN, todos os estados:'); print(t.filter(c('especie') == 'PN').sort(*[k for k in ('doc_id', 'versao') if k in t.columns]))
