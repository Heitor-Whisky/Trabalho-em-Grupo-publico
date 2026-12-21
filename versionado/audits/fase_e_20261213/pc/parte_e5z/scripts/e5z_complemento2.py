"""E5z, complemento 2 (forma compacta). Uso: e5z_complemento2.py <pacote>
Para cada caso de (a): posições distintas de tesouraria e de emitidas por (espécie, data_ref, valor), com o primeiro documento e a primeira entrega, o tipo de fonte e o bruto
(antes do ×1000); eventos do ledger; numa janela de datas."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B = Path(sys.argv[1]) / 'dados'
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_rows(80); pl.Config.set_fmt_str_lengths(30)
def p(t, x): print('\n###', t); print(x)
T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet'); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet'); EV = pl.read_parquet(B / 'eventos_ledger.parquet')
def comp(X, v):
    return (X.with_columns(bruto=pl.when(c('escala_corrigida_x1000')).then(c(v) / 1000).otherwise(c(v)))
            .sort('data_pub').group_by('especie', 'data_ref', v, 'tipo_doc').agg(c('doc_id').first().alias('doc'), c('data_pub').first().alias('pub1'), c('bruto').first(), c('escala_corrigida_x1000').first().alias('x1000'), pl.len().alias('n'))
            .sort('especie', 'data_ref', 'pub1'))
for cid, a, b in (('BR_CVM_020028', '2008-01-01', '2012-12-31'), ('BR_CVM_022365', '2011-01-01', '2014-06-30'), ('BR_CVM_027910', '2000-01-01', '2030-01-01'), ('BR_CVM_013986', '2023-01-01', '2030-01-01'),
                  ('BR_CVM_004537', '2018-06-01', '2021-06-30'), ('BR_CVM_019615', '2017-06-01', '2021-06-30'), ('BR_CVM_006505', '2019-06-01', '2023-06-30'), ('BR_CVM_021180', '2008-01-01', '2012-06-30')):
    f = lambda X: X.filter(c('company_id') == cid, c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date())
    p(f'{cid} tesouraria', comp(f(T), 'tesouraria'))
    p(f'{cid} emitidas', comp(f(E), 'emitidas'))
    p(f'{cid} eventos', EV.filter(c('company_id') == cid).select('classe', 'data_ex', 'label', 'razao', 'fontes', 'data_aprovacao').sort('data_ex'))
