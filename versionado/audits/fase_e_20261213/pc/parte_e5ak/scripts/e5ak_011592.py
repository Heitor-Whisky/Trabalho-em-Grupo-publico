"""E5ak: 011592 PN exata (acoes_diarias e conferencia_ancoras, E5ai contra E5ak) e a origem do ruído de fator_ajuste (base_diaria da camada contra base_mestre_diaria do eA4).
Uso: e5ak_011592.py <pacote_e5ai> <pacote_e5ak> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, OUT = sys.argv[1:4]
K = ['company_id', 'especie', 'data']
ad = [pl.read_parquet(f'{p}/camada_dados/dados/acoes_diarias.parquet').filter((c('company_id') == 'BR_CVM_011592') & (c('especie') == 'PN')) for p in (PA, PB)]
j = ad[0].join(ad[1], on=K, how='full', suffix='_b', coalesce=True)
d = j.filter(~c('emitidas').eq_missing(c('emitidas_b')) | ~c('tesouraria').eq_missing(c('tesouraria_b')))
g = d.with_columns((c('emitidas_b') - c('emitidas')).alias('dif_emitidas')).group_by('emitidas', 'emitidas_b', 'dif_emitidas', 'tesouraria', 'tesouraria_b', 'data_tes_b').agg(
    c('data').min().alias('de'), c('data').max().alias('ate'), pl.len().alias('dias')).sort('de')
print('011592 PN, acoes_diarias, dias que mudam:', d.height); print(g); g.write_csv(OUT + '/e5ak_011592_PN_exato.csv')
ca = [pl.read_parquet(f'{p}/camada_dados/dados/conferencia_ancoras.parquet').filter((c('company_id') == 'BR_CVM_011592') & (c('especie') == 'PN')) for p in (PA, PB)]
cj = ca[0].join(ca[1], on=['company_id', 'especie', 'data', 'fonte'], how='full', suffix='_b', coalesce=True).filter(c('data') >= pl.date(2018, 1, 1))
print('\n011592 PN, conferencia_ancoras desde 2018:'); print(cj.select('data', 'fonte', 'ancora', 'projetada', 'projetada_b', 'dif_log', 'dif_log_b', 'tratamento', 'tratamento_b').sort('data'))
# eventos da camada usados na espécie PN da 011592
ev = pl.read_parquet(PB + '/camada_dados/dados/eventos.parquet').filter(c('company_id') == 'BR_CVM_011592')
print('\neventos da camada, 011592:'); print(ev.select('classe', 'data_ex', 'label', 'razao', 'status', 'fonte').sort('data_ex'))
# origem do ruído: base_diaria (camada, v2_07) e base_mestre_diaria (eA4)
CIAS = ['BR_CVM_010456', 'BR_CVM_011975', 'BR_CVM_012572', 'BR_CVM_016101', 'BR_CVM_017973', 'BR_CVM_022470']
for rel in ('camada_dados/dados/base_diaria.parquet', 'dados/base_mestre_diaria.parquet'):
    a, b = [pl.read_parquet(f'{p}/{rel}', columns=['data', 'company_id', 'ticker', 'fator_ajuste', 'fechamento_ajustado']).filter(c('company_id').is_in(CIAS)) for p in (PA, PB)]
    x = a.join(b, on=['data', 'company_id', 'ticker'], how='inner', suffix='_b')
    print(f'\n{rel}: linhas das 6 companhias', a.height, b.height, '| fator_ajuste diferente (exato):', x.filter(~c('fator_ajuste').eq_missing(c('fator_ajuste_b'))).height,
          '| fechamento_ajustado diferente (exato):', x.filter(~c('fechamento_ajustado').eq_missing(c('fechamento_ajustado_b'))).height)
