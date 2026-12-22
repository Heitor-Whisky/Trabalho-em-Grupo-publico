"""E5ah item 2: para cada par de eventos do ledger na mesma companhia e espécie (pares_ledger_especie.csv), as linhas da capitalização documental que
projetam a quantidade PN do documento através da data ex (ref_efetiva_PN < data_ex <= d), e a razão emitidas/quantidade do documento. Só lê.
Uso: python -I e5ah_pares.py <pacote_dados> <saidas>"""
import sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
PAC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
c = pl.col
pares = pl.read_csv(OUT / 'pares_ledger_especie.csv', try_parse_dates=True)
cias = pares['company_id'].unique().to_list()
cd = pl.read_parquet(PAC / 'capitalizacao_documental.parquet', columns=['company_id', 'ano_mes', 'd', 'emitidas_PN', 'doc_PN', 'tipo_doc_PN', 'ref_efetiva_PN',
                                                                      'n_eventos_PN', 'evento_classe_sem_divisao_PN', 'q_PN', 'q_PNA', 'q_PNB', 'q_PNC']).filter(c('company_id').is_in(cias))
em = pl.read_parquet(PAC / 'acoes_docs_emitidas.parquet').filter(c('company_id').is_in(cias) & (c('especie') == 'PN')).select(
    'company_id', c('doc_id').cast(pl.Utf8).alias('doc_PN'), c('emitidas').alias('q_doc')).unique(['company_id', 'doc_PN'])
cd = cd.with_columns(c('doc_PN').cast(pl.Utf8), c('ref_efetiva_PN').cast(pl.Date), c('d').cast(pl.Date)).join(em, on=['company_id', 'doc_PN'], how='left')
out = []
for p in pares.iter_rows(named=True):
    dx = min(p['data_ex'], p['data_ex_b'])
    lin = cd.filter((c('company_id') == p['company_id']) & (c('ref_efetiva_PN') < dx) & (c('d') >= dx)).with_columns(
        (c('emitidas_PN') / c('q_doc')).alias('fator'), pl.lit(p['razao']).alias('razao'), pl.lit(p['classe']).alias('classe_a'), pl.lit(p['classe_b']).alias('classe_b'),
        pl.lit(dx).alias('data_ex'))
    out.append(lin)
o = pl.concat(out).with_columns(
    pl.when(((c('fator') / (c('razao') * c('razao'))) - 1).abs() < 0.01).then(pl.lit('razao_ao_quadrado'))
    .when(((c('fator') / c('razao')) - 1).abs() < 0.01).then(pl.lit('razao_uma_vez')).otherwise(pl.lit('outro')).alias('aplicacao'))
o.write_csv(OUT / 'pares_linhas_que_aplicam.csv')
pl.Config.set_tbl_rows(80); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_cols(20)
print(o.group_by('company_id', 'data_ex', 'classe_a', 'classe_b', 'razao', 'aplicacao').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'),
      c('evento_classe_sem_divisao_PN').sum().alias('sem_div')).sort('company_id', 'data_ex'))
print('linhas que aplicam:', o.height, '| ao quadrado:', o.filter(c('aplicacao') == 'razao_ao_quadrado').height)
