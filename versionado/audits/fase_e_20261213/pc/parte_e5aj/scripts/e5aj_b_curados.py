"""E5aj B: eventos curados do e01 (eventos_curados*.csv) sem par em camada_dados/dados/eventos.parquet (mesma companhia, classe ou PN com PN*, razão a 1%, até 60 dias),
e a razão entre mktcap_serie_v2 (só referência) e o valor do e04 (me_documental) nos meses seguintes. Uso: e5aj_b_curados.py <pacote> <fontes_versao> <saida>"""
import sys, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(50)
c = pl.col
PK, FON, OUT = sys.argv[1:4]
cu = []
for arq in (FON + '/brpr3_2023/eventos_curados.csv', FON + '/recuperacoes_v25/aplicar/eventos_curados_v25.csv'):
    cu.append(pl.read_csv(arq, infer_schema_length=0).with_columns(pl.lit(os.path.basename(os.path.dirname(arq)) + '/' + os.path.basename(arq)).alias('arquivo')))
cu = pl.concat(cu, how='diagonal_relaxed').with_columns(c('data_ex').str.to_date(), c('razao').cast(pl.Float64)).with_row_index('i')
print('curados:', cu.height)
ev = pl.read_parquet(PK + '/camada_dados/dados/eventos.parquet').select('company_id', c('classe').alias('classe_cam'), c('data_ex').alias('ex_cam'), c('razao').alias('razao_cam'), 'status', 'fonte')
m = cu.join(ev, on='company_id', how='left').with_columns(
    ((c('classe') == c('classe_cam')) | (c('classe').str.starts_with('PN') & c('classe_cam').str.starts_with('PN'))).fill_null(False).alias('_cl'),
    ((c('razao') / c('razao_cam') - 1).abs() <= 0.01).fill_null(False).alias('_rz'),
    ((c('ex_cam') - c('data_ex')).dt.total_days().abs() <= 60).fill_null(False).alias('_dt'))
par = m.filter(c('_cl') & c('_rz') & c('_dt'))
agg = par.group_by('i').agg(pl.concat_str([c('classe_cam'), c('ex_cam').cast(pl.Utf8), c('status')], separator=' ').alias('pares'),
                            c('status').is_in(['ok', 'ex_por_salto_de_preco']).any().alias('par_utilizavel'))
R = cu.join(agg, on='i', how='left').with_columns(c('pares').is_not_null().alias('tem_par'), c('par_utilizavel').fill_null(False))
print('com par (qualquer status):', R.filter(c('tem_par')).height, '| sem par:', R.filter(~c('tem_par')).height, '| com par só em status não usado (ex_nao_localizado etc.):', R.filter(c('tem_par') & ~c('par_utilizavel')).height)
sem = R.filter(~c('par_utilizavel'))
cd = pl.read_parquet(PK + '/dados/capitalizacao_documental.parquet').filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes', 'd', 'mktcap_serie_v2', 'me_documental')
lin = []
for r in sem.iter_rows(named=True):
    a0 = r['data_ex'].strftime('%Y-%m')
    s = cd.filter(c('company_id') == r['company_id'], c('ano_mes') >= a0).sort('ano_mes').head(4)
    s = s.with_columns((c('mktcap_serie_v2') / c('me_documental')).alias('serie_v2_sobre_e04'))
    for x in s.iter_rows(named=True):
        lin.append({**{k: r[k] for k in ('company_id', 'classe', 'data_ex', 'label', 'razao', 'arquivo', 'caso_evidencia', 'pares')}, 'ano_mes': x['ano_mes'],
                    'mktcap_serie_v2': x['mktcap_serie_v2'], 'me_documental_e04': x['me_documental'], 'serie_v2_sobre_e04': x['serie_v2_sobre_e04']})
L = pl.DataFrame(lin, infer_schema_length=None)
print(sem.select('company_id', 'classe', 'data_ex', 'label', 'razao', 'pares', 'arquivo').sort('company_id', 'data_ex'))
print(L.select('company_id', 'classe', 'data_ex', 'razao', 'ano_mes', 'mktcap_serie_v2', 'me_documental_e04', 'serie_v2_sobre_e04'))
R.drop('i').with_columns(c('pares').list.join(' | ')).write_csv(OUT + '/B_curados_e_par_na_camada.csv'); L.write_csv(OUT + '/B_curados_sem_par_mktcap.csv')
