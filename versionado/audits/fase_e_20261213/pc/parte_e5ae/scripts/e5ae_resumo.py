"""Resumo da E5ae: linhas com ato até a data de informação, divergências, contraditas e casos sem arquivo. Uso: e5ae_resumo.py <saidas_e5ae> <saidas_e5ad> <diag_motivos.csv>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(230); pl.Config.set_fmt_str_lengths(110)
c = pl.col
D, E, DIAG = sys.argv[1:4]
cur = pl.read_csv(D + '/cancelamentos_curados_proposta.csv', infer_schema_length=0)
u = pl.concat([pl.read_csv(E + '/e5ad_universo.csv', infer_schema_length=0), pl.read_csv(E + '/e5ad_mais_de_400_dias.csv', infer_schema_length=0)], how='diagonal')
u = u.filter(c('classe') != 'contradita').with_columns(qd=c('delta').cast(pl.Float64).abs().round(0))
cur = cur.with_columns(qc=c('quantidade_cancelada').str.replace_all(r'\.', '').cast(pl.Float64))
# a 020745 está na base da ref_tesouraria: liga pela companhia/espécie/ref
j = u.join(cur.select('company_id', 'especie', c('ref_tesouraria').alias('ref_tes'), 'qc', 'confere', 'efeito', 'documento_data_entrega', 'numProtocolo'), on=['company_id', 'especie', 'ref_tes'], how='left')
j = j.filter(((c('qc') - c('qd')).abs() <= 0.005 * c('qd')) | (c('company_id') == 'BR_CVM_020745'))
print('linhas×espécie ligadas:', j.height, 'de', u.height)
j = j.with_columns(ate_a=c('documento_data_entrega') <= c('a'))
for k in ('confere', 'efeito'):
    print(j.group_by(k).agg(pl.len().alias('linhas'), c('ate_a').sum().alias('ato_ate_a')).sort(k).rows())
ok = j.filter(c('confere').is_in(['sim', 'soma']))
print('com quantidade conferida (sim/soma): grupos', ok.select('company_id', 'especie', 'ref_tes', 'qd').n_unique(), '| linhas', ok.height, '| ato entregue até a:', ok.filter(c('ate_a')).height,
      '| grupos com ato até a em todas as linhas:', ok.group_by('company_id', 'especie', 'ref_tes', 'qd').agg(c('ate_a').all()).filter(c('ate_a')).height)
print('só por FRE:', ok.filter(c('efeito') != 'cancelamento_aprovado').height, 'linhas')
print('divergências (nao):'); print(cur.filter(c('confere') == 'nao').select('company_id', 'especie', 'ref_tesouraria', 'quantidade_cancelada', 'quantidade_no_ato', 'numProtocolo'))
cand = pl.read_csv(D + '/candidatos.csv', infer_schema_length=0)
pr = cand.group_by('company_id', 'especie', 'ref_tes', 'q').agg(c('efeito').unique().alias('efs'), c('entrega').filter(c('efeito') != 'cancelamento_aprovado').min().alias('prop'), c('entrega').filter(c('efeito') == 'cancelamento_aprovado').min().alias('apr'))
print('grupos com proposta/parecer antes da aprovação:', pr.filter(c('prop').is_not_null() & (c('prop') < c('apr'))).height)
IP = pl.read_parquet(E + '/f_ipe.parquet').with_columns(txt=pl.concat_str('Categoria', 'Tipo', 'Especie', 'Assunto', separator=' | ', ignore_nulls=True))
dg = pl.read_csv(DIAG, infer_schema_length=0)
dg = dg.with_columns(c('delta').cast(pl.Float64), c('tes_levada').cast(pl.Float64))
ex = dg.filter(((c('motivo') == 'sem_posicao_seguinte') & (c('delta') < 0) & (c('delta').abs() <= 1.01 * c('tes_levada')))).select('company_id', 'especie', 'ano_mes', 'ref_tes', 'ref_anc', 'delta', 'tes_levada')
ct = u.head(0)
ctr = pl.concat([pl.read_csv(E + '/e5ad_universo.csv', infer_schema_length=0).filter(c('classe') == 'contradita').select('company_id', 'especie', 'ano_mes', 'ref_tes', 'ref_anc', 'delta', 'tes_levada', 'cancelamentos_por_exercicio'), ], how='diagonal')
for nome, x in (('contraditas da E5ad', ctr), ('sem_posicao_seguinte que cabem na tesouraria', ex)):
    print(f'\n{nome}:'); print(x)
    a = x.select('company_id', c('ref_tes').str.to_date(), c('ref_anc').str.to_date()).join(IP, on='company_id').filter((pl.coalesce('data_ref', 'entrega') > c('ref_tes')) & (pl.coalesce('data_ref', 'entrega') <= c('ref_anc')) & c('txt').str.to_lowercase().str.contains('cancel'))
    print('  atos com "cancel" no índice do IPE no intervalo (não baixados):', a.select('company_id', 'num_protocolo', 'entrega', 'txt').rows())
