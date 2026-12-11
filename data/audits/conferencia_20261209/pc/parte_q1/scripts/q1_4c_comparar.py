"""Q1 passo 4c (cópia do p17b_4): a base inteira do ramo 48d8db2 contra a do master e1ca0abb, nas duas tabelas: quais linhas mudam e como."""
import json
from pathlib import Path
import polars as pl
c = pl.col
S = Path('C:/motor_execucoes/pendencias_quantidade_20261211/saida/q1_4'); K = ['company_id', 'ano_mes', 'finalidade']
res = {}
for n in ('v15_3', 'v2_24_bruta'):
    a = pl.read_parquet(S / f'bi_motor_q1m_{n}.parquet'); b = pl.read_parquet(S / f'bi_motor_q1b_{n}.parquet')
    j = a.join(b, on=K, suffix='_pr', how='full', coalesce=True)
    mud = j.filter(~c('me_documental').eq_missing(c('me_documental_pr')) | ~c('correcao_base_inteira').eq_missing(c('correcao_base_inteira_pr')))
    mud.write_csv(S / f'diferencas_ramo_master_{n}.csv')
    jd = pl.read_csv(S / f'bi_giro_ja_decidida_motor_q1b_{n}.csv')
    res[n] = {'linhas_master': a.height, 'linhas_pr': b.height, 'linhas_que_mudam': mud.height,
              'todas_liquidez_giro': mud.filter(c('correcao_base_inteira_pr') != 'liquidez_giro').height == 0,
              'me_pr_vazio_em_todas': mud.filter(c('me_documental_pr').is_not_null()).height == 0,
              'correcao_master_nessas_linhas': dict(mud.group_by(c('correcao_base_inteira').fill_null('nenhuma')).len().iter_rows()),
              'por_finalidade': dict(mud.group_by('finalidade').len().iter_rows()), 'companhias': mud['company_id'].n_unique(),
              'ja_decididas': jd.height, 'ja_decididas_correcao_master': dict(jd.join(a, on=K).group_by(c('correcao_base_inteira').str.split(':').list.first()).len().iter_rows()),
              'por_companhia': mud.group_by('company_id').agg(linhas=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max()).sort('company_id').rows()}
    print(n, json.dumps(res[n], ensure_ascii=False))
(S / 'diferencas_ramo_master.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), 'utf8')
