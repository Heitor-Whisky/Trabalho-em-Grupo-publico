"""016705 na prova E5au: as linhas da ata 1087964 nas emitidas (emitidas, q_normalizada, descarte), o estado temporal no corte de 2023-10-31 dos documentos PN de 03 a 10/2023 e os eventos PN da companhia em 2023. Só leitura."""
import sys
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300)
P = sys.argv[1]; c = pl.col; CID = 'BR_CVM_016705'
e = pl.read_parquet(P + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == CID)
print('colunas:', e.columns)
cols = [x for x in ('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'q_normalizada', 'descartado_por_inconsistencia', 'evidencia_exclusao', 'ln_razao_anterior', 'ln_razao_proximo') if x in e.columns]
print('\n# ata 1087964 nas emitidas'); print(e.filter(c('doc_id').cast(pl.Utf8) == '1087964').select(cols))
print('\n# PN de 2023-01 a 2023-12 por entrega'); print(e.filter(c('especie') == 'PN', c('data_pub').is_between(date(2023, 1, 1), date(2023, 12, 31))).sort('data_pub', 'data_ref').select(cols))
t = pl.read_parquet(P + '/dados/acoes_docs_emitidas_temporal.parquet').filter(c('company_id') == CID, c('especie') == 'PN')
print('\ncolunas temporal:', t.columns)
a = date(2023, 10, 31)
tc = [x for x in t.columns if x in ('tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'estado_desde', 'estado_ate', 'descartado', 'descartado_por_inconsistencia', 'evidencia_exclusao')]
print('\n# temporal PN vigente em 2023-10-31 (entregue até essa data, desde 2023-01)')
print(t.filter(c('estado_desde') <= a, (c('estado_ate').is_null()) | (c('estado_ate') > a), c('data_pub') >= date(2023, 1, 1), c('data_pub') <= a).sort('data_pub', 'data_ref').select(tc))
try:
    ev = pl.read_parquet(P + '/dados/eventos_especie.parquet')
    print('\ncolunas eventos:', ev.columns)
    print('# eventos da 016705'); print(ev.filter(c('company_id') == CID))
except Exception as x: print('eventos:', x)
