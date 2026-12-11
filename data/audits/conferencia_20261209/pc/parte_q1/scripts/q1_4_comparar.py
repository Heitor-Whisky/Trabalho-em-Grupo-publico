"""Q1 passo 4a, comparação: o giro do ramo 48d8db2 contra o do master e1ca0abb, linha a linha, nas duas tabelas: linhas que passam a ser
julgadas (por motivo anterior), as que viram NA e o detalhe de cada NA nova (preço carregado)."""
import json, sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col; K = ['company_id', 'ano_mes', 'finalidade']
S = Path('C:/motor_execucoes/pendencias_quantidade_20261211/saida/q1_4')
res = {}
for n in ('v15_3', 'v2_24_bruta'):
    m = pl.read_parquet(S / f'giro_medidas_motor_q1m_{n}.parquet'); b = pl.read_parquet(S / f'giro_medidas_motor_q1b_{n}.parquet')
    j = m.join(b, on=K, how='full', coalesce=True, suffix='_ramo')
    mud = j.filter(~c('julgada').eq_missing(c('julgada_ramo')) | ~c('motivo').eq_missing(c('motivo_ramo')) | ~c('detalhe').eq_missing(c('detalhe_ramo')))
    mud = mud.with_columns(motivo_master=c('motivo').str.split(' ').list.first(), motivo_ramo_curto=c('motivo_ramo').str.split(' ').list.first())
    mud.write_csv(S / f'giro_ramo_vs_master_{n}.csv')
    novas = mud.filter(~c('julgada').fill_null(False) & c('julgada_ramo'))
    na_novas = novas.filter(c('motivo_ramo') == 'abaixo_do_minimo')
    na_novas.write_csv(S / f'giro_na_novas_{n}.csv')
    res[n] = {'linhas_master': m.height, 'linhas_ramo': b.height, 'linhas_que_mudam': mud.height,
              'passam_a_ser_julgadas': novas.height,
              'por_motivo_anterior': dict(novas.group_by('motivo_master').len().sort('motivo_master').iter_rows()),
              'saida_no_ramo': dict(novas.group_by('motivo_ramo_curto').len().sort('motivo_ramo_curto').iter_rows()),
              'deixam_de_ser_julgadas': mud.filter(c('julgada').fill_null(False) & ~c('julgada_ramo').fill_null(False)).height,
              'mudam_sem_mudar_julgamento': mud.filter(c('julgada').eq_missing(c('julgada_ramo'))).height,
              'na_novas': na_novas.select(*K, 'me_documental_ramo' if 'me_documental_ramo' in na_novas.columns else 'me_documental', 'volume_12m_ramo', 'giro_12m_ramo', 'detalhe_ramo').rows()}
    print(n, json.dumps(res[n], ensure_ascii=False, default=str))
(S / 'giro_ramo_vs_master.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), 'utf8')
