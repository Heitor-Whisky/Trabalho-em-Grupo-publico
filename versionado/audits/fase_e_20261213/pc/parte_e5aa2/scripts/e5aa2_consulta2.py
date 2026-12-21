"""E5aa2 (d), sem circularidade: para cada linha da temporal que muda, as fontes que batem (2%) e estavam disponíveis no corte (estado_desde),
tiradas da _r29d (antes da regra nova: só posições já confirmadas) e do item 15.1 curado (entrega até o corte, a até 400 dias da referência).
Uso: e5aa2_consulta2.py <_r29d> <e5aa2> <item_15_1.csv> <saída>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, B = (Path(x) / 'dados' for x in sys.argv[1:3]); it = pl.read_csv(sys.argv[3], schema_overrides={'id_rad': pl.String}).with_columns(c('data_entrega').str.to_date()); O = Path(sys.argv[4])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(120)
qa = pl.read_parquet(A / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String)); qb = pl.read_parquet(B / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
xb = qb.join(qa, on=qb.columns, how='anti', nulls_equal=True)
indep = qa.filter(c('tesouraria') > 0, ~c('estado_tesouraria').str.starts_with('indeterminada_'))
out = []
for r in xb.sort('company_id', 'especie', 'data_ref').iter_rows(named=True):
    corte, v = r['estado_desde'], r['tesouraria']
    pos = indep.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], c('doc_id') != r['doc_id'], (c('tesouraria') / v - 1).abs() <= 0.02, c('estado_desde') <= corte)
    i1 = it.filter(c('company_id') == r['company_id'], c('especie') == r['especie'], (c('quantidade') / v - 1).abs() <= 0.02, (c('data_entrega') - pl.lit(r['data_ref'])).dt.total_days().abs() <= 400)
    out.append({'company_id': r['company_id'], 'especie': r['especie'], 'doc_id': r['doc_id'], 'data_ref': r['data_ref'], 'corte': corte, 'tesouraria': v,
                'posicoes_independentes_ate_o_corte': ' | '.join(f"{x['tipo_doc']} {x['doc_id']} ref {x['data_ref']} disponível {x['estado_desde']}" for x in pos.sort('data_ref').unique(['doc_id'], keep='first', maintain_order=True).iter_rows(named=True)) or None,
                'item_15_1_ate_o_corte': ' | '.join(f"FRE {x['id_rad']} entregue {x['data_entrega']}" for x in i1.filter(c('data_entrega') <= corte).iter_rows(named=True)) or None,
                'item_15_1_depois_do_corte': ' | '.join(f"FRE {x['id_rad']} entregue {x['data_entrega']}" for x in i1.filter(c('data_entrega') > corte).iter_rows(named=True)) or None})
d = pl.DataFrame(out); print(d); d.write_csv(O / 'd_por_corte_independente.csv')
print('linhas sem fonte independente até o corte:', d.filter(c('posicoes_independentes_ate_o_corte').is_null(), c('item_15_1_ate_o_corte').is_null()).height)
