"""E5w, acréscimo da revisão independente:
(1) posições de tesouraria ITR/DFP em que a decisão antiga cabia em 1% na base escolhida e a regra nova muda base ou referência efetiva; linhas afetadas, valor antes/depois;
(2) ITR/DFP com tesouraria > 0 cujas emitidas saem pos_evento_antecipado_confirmado (controle e ligada), com as linhas;
(3) 025399 (ITR 142510): linhas de 2024-09 a 2025-02 no controle e na ligada.
Uso: e5w_extra.py <controle> <ligada> <saidas>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
C, L, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(500); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(50)
d = pl.read_csv(O / 'posicoes_tesouraria_que_mudam.csv', try_parse_dates=True, infer_schema_length=0).filter(c('tipo_doc').is_in(['ITR', 'DFP']))
d = d.with_columns(c('ln_tes_base_pre').cast(pl.Float64), c('ln_tes_base_pos').cast(pl.Float64))
d = d.with_columns(ln_escolhida=pl.when(c('base_tesouraria') == 'pos_evento').then(c('ln_tes_base_pos')).otherwise(c('ln_tes_base_pre')))
um = d.filter(c('ln_escolhida').abs() < 0.01, c('origem_base_tesouraria').is_in(['documento_anterior', 'entrega_anterior_da_mesma_referencia']),
              (c('base_tesouraria') != c('base_tesouraria_lig')) | (c('data_ref_efetiva') != c('data_ref_efetiva_lig')))
um.write_csv(O / 'extra1_posicoes_em_1pct_que_mudam.csv')
print('### (1) decisão antiga dentro de 1% e a nova muda base ou referência efetiva:', um.height, 'posições,', um['company_id'].n_unique(), 'cias')
print(um.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'ln_escolhida', 'data_ref_efetiva', 'base_tesouraria_lig', 'origem_base_tesouraria_lig', 'data_ref_efetiva_lig'))
lm = pl.read_csv(O / 'linhas_que_mudam.csv', infer_schema_length=0)
docs = {f"{r['company_id'][-6:]} {r['especie']} {r['doc_id']}" for r in um.iter_rows(named=True)}
la = lm.filter(c('posicao').map_elements(lambda s: any(x in s for x in docs), return_dtype=pl.Boolean))
la.write_csv(O / 'extra1_linhas.csv')
print('linhas dessas posições:'); print(la.select('company_id', 'finalidade', 'ano_mes', 'posicao', 'efeito', 'me_documental', 'me_documental_b', 'variacao_pct', 'cols_mudam'))
# (2)
k = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao']
for rot, B in (('controle', C), ('ligada', L)):
    E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet').filter(c('tipo_doc').is_in(['ITR', 'DFP']), c('base_do_documento') == 'pos_evento_antecipado_confirmado')
    T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet').filter(c('tipo_doc').is_in(['ITR', 'DFP']))
    j = E.select(*k, 'data_ref', 'data_pub', 'emitidas', 'base_do_documento', c('data_ref_efetiva').alias('ref_ef_emit'), 'fator_para_base_anterior').join(
        T.select(*k, 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', c('data_ref_efetiva').alias('ref_ef_tes')), on=k, how='left')
    jp = j.filter(c('tesouraria') > 0)
    print(f'\n### (2) {rot}: ITR/DFP com emitidas pos_evento_antecipado_confirmado: {j.height}; com tesouraria > 0: {jp.height}')
    print(j)
    if jp.height:
        cap = pl.read_parquet(B / 'capitalizacao_documental.parquet'); res = []
        for e in ('ON', 'PN'):
            dd = jp.filter(c('especie') == e).select('company_id', c('doc_id').alias(f'tes_doc_{e}')).unique()
            res.append(cap.join(dd, on=['company_id', f'tes_doc_{e}']).select('company_id', 'finalidade', 'ano_mes', 'me_documental', f'doc_{e}', f'tes_doc_{e}', f'emitidas_{e}', f'tes_{e}'))
        print(pl.concat(res, how='diagonal'))
    j.write_csv(O / f'extra2_antecipado_confirmado_{rot}.csv')
# (3)
for rot, B in (('controle', C), ('ligada', L)):
    cap = pl.read_parquet(B / 'capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_025399', c('ano_mes') >= '2024-08', c('ano_mes') <= '2025-03')
    print(f'\n### (3) 025399 {rot}'); print(cap.select('finalidade', 'ano_mes', 'me_documental', 'emitidas_ON', 'tes_ON', 'q_ON', 'doc_ON', 'tes_doc_ON').sort('finalidade', 'ano_mes'))
