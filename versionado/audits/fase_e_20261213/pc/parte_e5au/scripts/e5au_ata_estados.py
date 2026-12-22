"""016705: todos os estados temporais da ata 1087964 (PN e ON) e a capitalização de 03 a 09/2023 na E5au (PN: documento, emitidas, me). Só leitura."""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float('full')
P = sys.argv[1]; c = pl.col; CID = 'BR_CVM_016705'
t = pl.read_parquet(P + '/dados/acoes_docs_emitidas_temporal.parquet').filter(c('company_id') == CID, c('doc_id').cast(pl.Utf8) == '1087964')
print(t.select('especie', 'estado_desde', 'estado_ate', 'emitidas', 'descartado_por_inconsistencia', *[x for x in ('evidencia_exclusao',) if x in t.columns]).sort('especie', 'estado_desde'))
k = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == CID, c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit('2023-03'), pl.lit('2023-09')))
print(k.sort('ano_mes', 'finalidade').select('ano_mes', 'finalidade', 'me_documental', 'mktcap_serie_v2', 'doc_PN', 'emitidas_PN', 'q_PN', 'doc_ON', 'emitidas_ON', 'leitura_descartada_data_prova'))
