"""E5aa2, revisão: (c) fontes reconstruídas da _r29d (antes da regra, sem as próprias posições confirmadas), com entrega; (g) linhas únicas por companhia;
(e) as 10 linhas da 002429 e as posições PN zero desde a DFP 2020; (f) eventos da 011312 em 2022-2023. Uso: <_r29d> <e5aa2> <saída>"""
import sys; from pathlib import Path; from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, B = (Path(x) / 'dados' for x in sys.argv[1:3]); O = Path(sys.argv[3])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(80)
ta = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String)); tb = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
pos = ta.filter(c('tesouraria').is_not_null(), c('tesouraria') >= 0, ~c('estado_tesouraria').str.starts_with('indeterminada_'), c('data_ref').is_not_null())
out = []
for r in tb.filter(c('conferencia_tesouraria_vizinhos') == 'escala_x1000_igual_a_vizinha_distante').iter_rows(named=True):
    q = pos.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('doc_id') != r['doc_id'])
    for lado, qq in (('anterior', q.filter(c('data_ref') <= r['data_ref']).sort('data_ref', 'data_pub', 'doc_id', 'versao').tail(1)),
                     ('seguinte', q.filter(c('data_ref') >= r['data_ref']).sort('data_ref', 'data_pub', 'doc_id', 'versao', descending=[False, True, True, True]).head(1))):
        for s in qq.iter_rows(named=True):
            out.append({'company_id': r['company_id'], 'especie': r['especie'], 'doc': f"{r['tipo_doc']} {r['doc_id']}", 'data_ref': r['data_ref'], 'entrega': r['data_pub'], 'tesouraria': r['tesouraria'],
                        'lado': lado, 'fonte': f"{s['tipo_doc']} {s['doc_id']} v{s['versao']}", 'ref_fonte': s['data_ref'], 'entrega_fonte': s['data_pub'], 'dias_ref': (r['data_ref'] - s['data_ref']).days,
                        'valor_fonte': s['tesouraria'], 'razao_crua': r['tesouraria'] / s['tesouraria'] if s['tesouraria'] else None, 'confirma_2pct': bool(s['tesouraria']) and abs(r['tesouraria'] / s['tesouraria'] - 1) <= 0.02,
                        'fonte_entregue_antes_da_posicao': s['data_pub'] is not None and r['data_pub'] is not None and s['data_pub'] <= r['data_pub']})
d = pl.DataFrame(out); print('### (c) 002429, fontes reconstruídas da _r29d'); print(d); d.write_csv(O / 'c_002429_fontes_r29d.csv')
KL = ['company_id', 'finalidade', 'ano_mes']
L = pl.read_parquet(B / 'capitalizacao_documental.parquet')
g = L.filter(c('tesouraria_para_leitura_ON').str.contains('indeterminada') | c('tesouraria_para_leitura_PN').str.contains('indeterminada'))
print('\n### (g) linhas únicas com indeterminada_* em ON ou PN:', g.height, '| com me_documental nulo:', g.filter(c('me_documental').is_null()).height)
gg = g.with_columns(causa=pl.concat_str([c('tesouraria_para_leitura_ON').fill_null(''), c('tesouraria_para_leitura_PN').fill_null('')], separator=' / '))
r = gg.group_by('company_id').agg(pl.len().alias('linhas'), (c('finalidade') == 'mensal').sum().alias('mensais'), (c('finalidade') != 'mensal').sum().alias('dezembro'),
                                  c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('causa').unique().sort().str.join(' ; ')).sort('company_id')
print(r); print('companhias:', r.height); r.write_csv(O / 'g_na_indeterminada_por_companhia.csv')
x = L.filter(c('company_id') == 'BR_CVM_002429', c('ano_mes').is_between(pl.lit('2019-12'), pl.lit('2021-01'))).join(
    pl.read_csv(O / 'b_linhas_mudam.csv').select(KL), on=KL).select(*KL, 'me_documental', 'emitidas_ON', 'tes_ON', 'circ_ON', 'emitidas_PN', 'tes_PN', 'circ_PN').sort('finalidade', 'ano_mes')
print('\n### (e) 002429: as 10 linhas na E5aa2'); print(x); x.write_csv(O / 'e_002429_10_linhas.csv')
z = tb.filter(c('company_id') == 'BR_CVM_002429', c('especie') == 'PN', c('data_ref') >= date(2020, 12, 31)).join(ta.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', c('tesouraria').alias('tes_r29d'), c('estado_tesouraria').alias('estado_r29d')), on=['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref'])
print('\n### (e) 002429 PN desde a DFP 2020:', z.height, 'posições; iguais à _r29d:', z.filter(c('tesouraria').eq_missing(c('tes_r29d')), c('estado_tesouraria') == c('estado_r29d')).height,
      '; zero:', z.filter(c('tesouraria') == 0).height, '; última ref:', z['data_ref'].max())
ev = pl.read_parquet(B / 'eventos_ledger.parquet') if (B / 'eventos_ledger.parquet').exists() else None
if ev is not None:
    print('\n### (f) eventos da 011312 de 2021 a 2023'); dc = 'data_ex' if 'data_ex' in ev.columns else ev.columns[1]
    print(ev.filter(c('company_id') == 'BR_CVM_011312').filter(c(dc).cast(pl.String).is_between(pl.lit('2021-01-01'), pl.lit('2023-12-31'))))
