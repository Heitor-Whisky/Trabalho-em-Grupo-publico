"""E5aj B (resumo): para cada evento curado, o evento da camada mais próximo da mesma companhia (qualquer classe e razão, até 400 dias), e a razão
mktcap_serie_v2 / me_documental (e04) no mês do evento e nos 3 seguintes, comparada a 1/razão do evento. Uso: e5aj_b2_resumo.py <pacote> <saida>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(280); pl.Config.set_fmt_str_lengths(40)
c = pl.col
PK, OUT = sys.argv[1:3]
cu = pl.read_csv(OUT + '/B_curados_e_par_na_camada.csv', infer_schema_length=0).with_columns(c('data_ex').str.to_date(), c('razao').cast(pl.Float64)).with_row_index('i')
ev = pl.read_parquet(PK + '/camada_dados/dados/eventos.parquet')
print('camada eventos:', ev.height, ev.columns)
pr = cu.join(ev.select('company_id', c('classe').alias('cl_cam'), c('data_ex').alias('ex_cam'), c('razao').alias('rz_cam'), 'status'), on='company_id', how='inner').with_columns(
    (c('ex_cam') - c('data_ex')).dt.total_days().alias('dias')).filter(c('dias').abs() <= 400).sort('i', c('dias').abs()).group_by('i', maintain_order=True).first()
L = pl.read_csv(OUT + '/B_curados_sem_par_mktcap.csv', infer_schema_length=0).with_columns(c('data_ex').str.to_date(), c('razao').cast(pl.Float64), c('serie_v2_sobre_e04').cast(pl.Float64))
rs = L.group_by('company_id', 'classe', 'data_ex', 'razao', maintain_order=True).agg(c('serie_v2_sobre_e04').alias('r'), c('ano_mes').alias('meses'))
R = cu.join(pr.select('i', 'cl_cam', 'ex_cam', 'rz_cam', 'status', 'dias'), on='i', how='left').join(rs, on=['company_id', 'classe', 'data_ex', 'razao'], how='left').with_columns(
    c('r').list.get(0, null_on_oob=True).alias('r_mes0'), c('r').list.get(-1, null_on_oob=True).alias('r_mes3'),
    ((c('r').list.get(0, null_on_oob=True) * c('razao') - 1).abs() < 0.02).alias('mes0_igual_1_sobre_razao'))
print(R.select('company_id', 'classe', 'data_ex', 'label', 'razao', 'cl_cam', 'ex_cam', 'rz_cam', 'status', 'dias', 'r_mes0', 'r_mes3', 'mes0_igual_1_sobre_razao'))
print('\nresumo mes0 = 1/razão:', R['mes0_igual_1_sobre_razao'].value_counts())
R = R.with_columns(pl.when(c('r_mes0').is_null()).then(pl.lit('sem_mes')).when((c('r_mes0') - 1).abs() < 0.01).then(pl.lit('igual_1pct'))
                   .when((c('r_mes0') * c('razao') - 1).abs() < 0.02).then(pl.lit('fator_inteiro')).otherwise(pl.lit('outro')).alias('categoria'))
print('categorias disjuntas (nessa ordem):'); print(R['categoria'].value_counts().sort('categoria'))
print('com evento da camada a até 10 dias (qualquer classe, razão a 1%):'); print(R.filter(c('dias').abs() <= 10, ((c('rz_cam') / c('razao')) - 1).abs() <= 0.01).select('company_id', 'classe', 'data_ex', 'razao', 'cl_cam', 'ex_cam', 'rz_cam', 'categoria'))
print('mes0 a menos de 1% de 1:', R.filter((c('r_mes0') - 1).abs() < 0.01).height, '| mes0 nulo:', R.filter(c('r_mes0').is_null()).height)
R.drop('i').with_columns(c('r').cast(pl.List(pl.Utf8)).list.join(' '), c('meses').list.join(' ')).write_csv(OUT + '/B_resumo_por_evento.csv')
