"""E5aw: documentos do período (com o que já está no PC: as tabelas dos pacotes) das companhias cuja triagem muda: 027626 ON (linha para leitura que muda de valor) e
011215 ON e PN (ITR/DFP que passam a cair como quantidade impossível contra o FRE 105171 livrado). Mostra os dois pacotes, os eventos e as linhas da capitalização. Só leitura.
Uso: e5aw_periodo.py <pacote_r52> <pacote_e5aw>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(16); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(45)
pl.Config.set_tbl_hide_dataframe_shape(True); pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_hide_column_data_types(True)
c = pl.col
PA, PB = sys.argv[1:3]
CASOS = [('BR_CVM_027626', 'ON', (2024, 1, 1), (2025, 9, 30)), ('BR_CVM_011215', 'ON', (2019, 6, 1), (2023, 6, 30)), ('BR_CVM_011215', 'PN', (2019, 6, 1), (2023, 6, 30))]
for cid, esp, a, b in CASOS:
    for nome, P in (('_r52', PA), ('_e5aw', PB)):
        e = pl.read_parquet(P + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == cid, c('especie') == esp, c('data_ref_efetiva').is_between(pl.date(*a), pl.date(*b))).sort('data_ref_efetiva', 'data_pub')
        print(f'\n### {cid} {esp} {nome}'); print(e.select('tipo_doc', 'doc_id', 'versao', 'data_ref_efetiva', 'data_pub', 'emitidas', 'escala_corrigida_x1000', 'descartado_por_inconsistencia', 'evidencia_exclusao'))
    print(pl.read_parquet(PB + '/dados/eventos_especie.parquet').filter(c('company_id') == cid, c('especie') == esp))
for cid in ('BR_CVM_011215', 'BR_CVM_027626'):
    x = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == cid)
    print(f'\n{cid}: linhas da capitalização na _r52 {x.height}, de {x["ano_mes"].min()} a {x["ano_mes"].max()}')
