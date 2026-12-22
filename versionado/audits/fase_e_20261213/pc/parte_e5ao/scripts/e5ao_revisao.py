"""E5ao, revisão: (1) a razão série/e04 no mês 0 da E5aj (pacote _e5ai) contra a recalculada na _e5am, evento a evento; (2) 021725 de 2016-11 a 2017-02 na
mktcap_mensal da camada e da referência; (3) para cada evento inferido que some da referência, o evento do razão mais perto (mesma companhia, até 60 dias);
(4) conferencia/linhas.csv da _e5am contra a da _e5ao, tabela a tabela. Uso: e5ao_revisao.py <pacote_e5am> <pacote_e5ao> <saidas_e5aj> <saidas_e5ao>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, AJ, SO = sys.argv[1:5]
# (1)
aj = pl.read_csv(AJ + '/B_resumo_por_evento.csv', infer_schema_length=0).select('company_id', 'classe', 'data_ex', c('r_mes0').cast(pl.Float64).alias('r_e5aj'), c('categoria').alias('cat_e5aj'))
ao = pl.read_csv(SO + '/e5ao_curados_categorias.csv', infer_schema_length=0).select('company_id', 'classe', 'data_ex', c('r_e5am').cast(pl.Float64), 'cat_e5am', 'cat_e5ao', c('r_e5ao').cast(pl.Float64))
j = aj.join(ao, on=['company_id', 'classe', 'data_ex'], how='full', coalesce=True)
print('(1) eventos:', j.height)
d = j.filter(((c('r_e5aj') - c('r_e5am')).abs() > 1e-9) | (c('r_e5aj').is_null() != c('r_e5am').is_null()) | (c('cat_e5aj') != c('cat_e5am')))
print('eventos em que a razão do mês 0 da E5aj (_e5ai) difere da recalculada na _e5am, ou a categoria muda:', d.height); print(d.sort('company_id', 'data_ex'))
# (2)
for nome, p in (('camada', PB + '/camada_dados/dados/mktcap_mensal.parquet'), ('referência', PB + '/camada_dados/referencia/mktcap_mensal.parquet')):
    m = pl.read_parquet(p).filter(c('company_id') == 'BR_CVM_021725', c('ano_mes').is_between(pl.lit('2016-11'), pl.lit('2017-02'))).sort('ano_mes')
    print(f'\n(2) 021725, mktcap_mensal da {nome}:'); print(m.select('ano_mes', 'data_mes', 'mktcap_total', 'ticker_ON', 'fechamento_ON', 'dias_desde_ultimo_negocio_ON', 'acoes_ON', 'marcas'))
# (3)
ev = pl.read_parquet(PB + '/dados/eventos_especie.parquet')
su = pl.read_csv(SO + '/e5ao_inferidos_sumidos.csv', infer_schema_length=0)
print('\n(3) inferidos sumidos:', su.columns)
su = su.with_columns(c('data_ex').str.to_date()).with_row_index('k')
x = su.join(ev.select('company_id', c('especie').alias('esp_razao'), c('data_ex').alias('ex_razao'), c('razao').alias('razao_razao')), on='company_id', how='left').with_columns(
    (c('ex_razao') - c('data_ex')).dt.total_days().alias('dias')).with_columns(pl.when(c('dias').abs() <= 60).then(c('dias')).alias('dias'))
x = x.sort('k', c('dias').abs(), nulls_last=True).group_by('k', maintain_order=True).first()
print(x.drop('k'))
print('sumidos com evento do razão a até 60 dias:', x.filter(c('dias').is_not_null()).height, 'de', x.height)
# (4)
la = pl.read_csv(PA + '/conferencia/linhas.csv', infer_schema_length=0); lb = pl.read_csv(PB + '/conferencia/linhas.csv', infer_schema_length=0)
k = ['lado', 'tabela']
num = ['linhas_pacote', 'linhas_referencia', 'so_no_pacote', 'so_na_referencia']
z = la.join(lb, on=k, how='full', coalesce=True, suffix='_b').with_columns([c(n).cast(pl.Int64) for n in num] + [c(n + '_b').cast(pl.Int64) for n in num])
z = z.filter(pl.any_horizontal([c(n).ne_missing(c(n + '_b')) for n in num]))
print('\n(4) linhas.csv, tabelas que mudam:'); print(z.select(*k, *[s for n in num for s in (n, n + '_b')]))
for n in ('so_no_pacote', 'so_na_referencia'):
    print(n, 'soma _e5am:', la[n].cast(pl.Int64).sum(), '| soma _e5ao:', lb[n].cast(pl.Int64).sum())
print('eventos_especie (dados) da _e5ao:', ev.height, 'linhas')
