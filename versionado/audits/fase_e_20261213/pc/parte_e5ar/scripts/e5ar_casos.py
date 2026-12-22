"""E5ar: leituras que sobraram na fase E, só leitura sobre a _e5aq. Para cada caso, as linhas do e04 na janela (documento, quantidades, tesouraria, preço, me_documental,
série, marcas) e as divulgações do índice do IPE no pacote (dados/ipe_divulgacoes_capital) na janela. Uso: e5ar_casos.py <pacote_e5aq> <saida>"""
import sys, os
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full")
c = pl.col
P, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
cd = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet')
ipe = pl.read_parquet(P + '/dados/ipe_divulgacoes_capital.parquet')
COLS = ['ano_mes', 'finalidade', 'doc_ON', 'tipo_doc_ON', 'ref_efetiva_ON', 'pub_ON', 'emitidas_ON', 'tes_ON', 'circ_ON', 'p_ON', 'me_ON', 'doc_PN', 'tipo_doc_PN', 'ref_efetiva_PN', 'pub_PN',
        'emitidas_PN', 'tes_PN', 'circ_PN', 'p_PN', 'me_PN', 'q_PNA', 'q_PNB', 'p_PNA', 'p_PNB', 'me_documental', 'mktcap_serie_v2', 'causa_sem_valor', 'sem_tesouraria_publicada',
        'tesouraria_sem_incerteza_conhecida', 'motivo_incerteza_tesouraria', 'tes_doc_ON', 'tes_ref_ON', 'tes_doc_PN', 'tes_ref_PN', 'recon_status_ON', 'recon_status_PN',
        'n_conversoes_ON', 'n_conversoes_PN', 'n_fluxos_ON', 'n_fluxos_PN']
CASOS = [('021636', '2018-09', '2020-06', date(2018, 6, 1), date(2020, 9, 30), None), ('004537', '2020-01', '2020-12', date(2019, 10, 1), date(2021, 3, 31), None),
         ('016101', '2024-05', '2025-01', date(2024, 3, 1), date(2025, 4, 30), None), ('020710', '2010-01', '2026-12', date(2010, 1, 1), date(2026, 12, 31), 'formacao'),
         ('022799', '2010-01', '2026-12', date(2010, 1, 1), date(2026, 12, 31), 'formacao'), ('080152', '2020-01', '2022-09', date(2019, 12, 1), date(2022, 12, 31), None),
         ('011312', '2024-05', '2025-03', date(2024, 3, 1), date(2025, 6, 30), None)]
for cvm, m0, m1, d0, d1, modo in CASOS:
    cid = 'BR_CVM_' + cvm
    x = cd.filter(c('company_id') == cid, c('ano_mes').is_between(pl.lit(m0), pl.lit(m1)))
    if modo == 'formacao':
        x = x.filter(c('finalidade') != 'mensal')
    x = x.select([k for k in COLS if k in cd.columns]).sort('ano_mes', 'finalidade')
    x.write_csv(f'{OUT}/e5ar_{cvm}_e04.csv')
    print(f'\n########## {cvm}: e04 de {m0} a {m1}' + (' (só formação)' if modo else ''))
    print(x.write_csv())
    y = ipe.filter(c('company_id') == cid, c('data_entrega_ipe').is_between(d0, d1)).sort('data_entrega_ipe').select('data_entrega_ipe', 'data_referencia_ipe', 'categoria', 'tipo', 'assunto', 'protocolo')
    y.write_csv(f'{OUT}/e5ar_{cvm}_ipe.csv')
    print(f'--- {cvm}: índice do IPE de {d0} a {d1}: {y.height} divulgações'); print(y.write_csv())
