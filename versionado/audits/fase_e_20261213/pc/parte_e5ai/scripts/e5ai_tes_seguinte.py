"""E5ai: tesouraria de PN publicada (acoes_docs_tesouraria do e5ai) em volta das linhas sem causa conhecida, para comparar com a tesouraria antes e depois.
Uso: e5ai_tes_seguinte.py <pacote_e5ai> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(200); pl.Config.set_float_precision(2)
c = pl.col
PB, OUT = sys.argv[1:3]
tes = pl.read_parquet(PB + '/dados/acoes_docs_tesouraria.parquet')
lim = {'BR_CVM_012653': ('2023-12-01', '2025-01-01'), 'BR_CVM_013986': ('2009-06-01', '2011-12-31'), 'BR_CVM_014320': ('2010-01-01', '2011-12-31')}
out = []
for cid, (a, b) in lim.items():
    s = tes.filter(c('company_id') == cid, c('especie') == 'PN', c('data_ref').cast(pl.Utf8).is_between(pl.lit(a), pl.lit(b))) \
        .select('company_id', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_tesouraria', 'base_tesouraria').unique().sort('data_ref', 'data_pub')
    print(s); out.append(s)
pl.concat(out).write_csv(OUT + '/e5ai_sem_causa_tesouraria_publicada.csv')
